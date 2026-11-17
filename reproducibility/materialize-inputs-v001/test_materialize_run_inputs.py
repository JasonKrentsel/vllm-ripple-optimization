"""CPU-only adversarial/archive tests; fixtures retained, never recursively deleted."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
from types import SimpleNamespace
import unittest
import uuid

import materialize_run_inputs as subject

HERE = Path(__file__).resolve().parent
WORK = HERE / "test-artifacts" / uuid.uuid4().hex


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tar_bytes(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, content, kind in entries:
            item = tarfile.TarInfo(name)
            item.type = kind
            item.size = len(content) if kind == tarfile.REGTYPE else 0
            if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
                item.linkname = "../../outside"
            archive.addfile(item, io.BytesIO(content) if item.size else None)
    return stream.getvalue()


class MaterializeTests(unittest.TestCase):
    def fixture(self, files=None, entries=None, raw=None):
        root = WORK / uuid.uuid4().hex
        root.mkdir(parents=True)
        files = files if files is not None else [("source.py", b"print('ok')\n")]
        if raw is None:
            entries = entries if entries is not None else [(n,b,tarfile.REGTYPE) for n,b in files]
            raw = tar_bytes(entries)
        manifest = {
            "run_id": "test-run", "source_git_commit": "a" * 40,
            "files": [{"path":n,"bytes":len(b),"sha256":sha(b)} for n,b in files],
            "source_snapshot":{"path":"inputs-snapshot.tar","bytes":len(raw),"sha256":sha(raw)},
        }
        (root / "inputs-snapshot.tar").write_bytes(raw)
        path = root / "inputs-manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return root, path, manifest

    def rewrite(self, path, manifest):
        path.write_text(json.dumps(manifest), encoding="utf-8")

    def refused(self, path, destination):
        with self.assertRaises((subject.ValidationError, OSError)):
            subject.materialize(path, destination)
        self.assertFalse(os.path.lexists(destination), "Invalid inputs created a destination")

    def test_preserves_lf_crlf_mixed_binary_empty_and_long_pax_names(self):
        files = [("lf.py",b"one\ntwo\n"), ("crlf.json",b"{\r\n}\r\n"),
                 ("nested/mixed.txt",b"a\r\nb\nc\r"), ("binary.dat",bytes(range(256))),
                 ("empty.txt",b""), ("long/"+"a"*120+".txt",b"long"),
                 ("unicode/caf\u00e9.txt",b"unicode path")]
        root,path,_=self.fixture(files)
        report=subject.materialize(path,root/"restored")
        self.assertEqual(report["file_count"],len(files))
        self.assertTrue(report["post_write_verified"])
        for name,content in files:
            self.assertEqual((root/"restored"/name).read_bytes(),content)
        actual={p.relative_to(root/"restored").as_posix() for p in (root/"restored").rglob("*") if p.is_file()}
        self.assertEqual(actual,{n for n,_ in files})

    def test_verify_only_does_not_create_destination_or_change_inputs(self):
        root,path,_=self.fixture()
        before={p.name:sha(p.read_bytes()) for p in root.iterdir()}
        result=subject.materialize(path)
        self.assertEqual(result["status"],"verified")
        self.assertEqual(before,{p.name:sha(p.read_bytes()) for p in root.iterdir()})

    def test_wrong_archive_hash(self):
        root,path,m=self.fixture();m["source_snapshot"]["sha256"]="0"*64
        self.rewrite(path,m);self.refused(path,root/"out")

    def test_wrong_archive_size(self):
        root,path,m=self.fixture();m["source_snapshot"]["bytes"]+=1
        self.rewrite(path,m);self.refused(path,root/"out")

    def test_wrong_member_hash_and_size(self):
        for field,value in [("sha256","0"*64),("bytes",999)]:
            with self.subTest(field=field):
                root,path,m=self.fixture();m["files"][0][field]=value
                self.rewrite(path,m);self.refused(path,root/"out")

    def test_traversal_absolute_drive_backslash_and_nonportable_paths(self):
        for name in ["../escape", "safe/../../escape", "/absolute", "C:/drive",
                     "safe\\escape", "./file", "a//b", "a/", "NUL.txt", "COM1",
                     "trailing.", "space ", "a:stream", "bad\x00name", "a/../b"]:
            with self.subTest(name=name):
                root,path,m=self.fixture();m["files"][0]["path"]=name
                self.rewrite(path,m);self.refused(path,root/"out")

    def test_archive_member_path_is_checked_independently(self):
        for name in ["../escape", "/absolute", "C:/drive", "a\\b"]:
            with self.subTest(name=name):
                root,path,_=self.fixture(entries=[(name,b"bad",tarfile.REGTYPE)])
                self.refused(path,root/"out")

    def test_links_devices_fifo_directory_are_refused(self):
        for kind in [tarfile.SYMTYPE,tarfile.LNKTYPE,tarfile.CHRTYPE,tarfile.BLKTYPE,
                     tarfile.FIFOTYPE,tarfile.DIRTYPE]:
            with self.subTest(kind=kind):
                root,path,_=self.fixture(files=[("source.py",b"")],
                                         entries=[("source.py",b"",kind)])
                self.refused(path,root/"out")

    def test_duplicate_archive_member(self):
        item=("source.py",b"print('ok')\n",tarfile.REGTYPE)
        root,path,_=self.fixture(entries=[item,item]);self.refused(path,root/"out")

    def test_unlisted_and_missing_members(self):
        for entries in [[("source.py",b"print('ok')\n",tarfile.REGTYPE),
                         ("extra.py",b"bad",tarfile.REGTYPE)], []]:
            with self.subTest(entries=len(entries)):
                root,path,_=self.fixture(entries=entries);self.refused(path,root/"out")

    def test_manifest_duplicate_aliases_and_file_directory_conflicts(self):
        for names in [("same","same"),("a","A"),("a","a/b"),
                      ("Dir/a","dir/b"),("caf\u00e9/a","cafe\u0301/b")]:
            with self.subTest(names=names):
                root,path,_=self.fixture(files=[(n,b"x") for n in names])
                self.refused(path,root/"out")

    def test_existing_destination_directory_and_file_are_preserved(self):
        for directory in [True,False]:
            with self.subTest(directory=directory):
                root,path,_=self.fixture();dest=root/"existing"
                if directory:
                    dest.mkdir();marker=dest/"keep.txt"
                else: marker=dest
                marker.write_bytes(b"do not change\r\n")
                with self.assertRaises(subject.ValidationError):
                    subject.materialize(path,dest)
                self.assertEqual(marker.read_bytes(),b"do not change\r\n")

    def test_no_source_snapshot_fails_closed(self):
        root,path,m=self.fixture();del m["source_snapshot"]
        self.rewrite(path,m);self.refused(path,root/"out")

    def test_archive_path_traversal_in_manifest(self):
        root,path,m=self.fixture();m["source_snapshot"]["path"]="../inputs-snapshot.tar"
        self.rewrite(path,m);self.refused(path,root/"out")

    def test_duplicate_json_keys(self):
        root,path,_=self.fixture();path.write_text('{"files":[],"files":[]}',encoding="utf-8")
        self.refused(path,root/"out")

    def test_malformed_tar_and_concatenated_archive_are_refused(self):
        valid=tar_bytes([("source.py",b"print('ok')\n",tarfile.REGTYPE)])
        corrupt=bytearray(valid);corrupt[148:156]=b"badchksm"
        for raw in [bytes(corrupt),valid+valid,valid+b"nonzero"+b"\0"*(512-7),valid[:1024]]:
            with self.subTest(size=len(raw)):
                root,path,_=self.fixture(raw=raw);self.refused(path,root/"out")

    def test_unknown_pax_metadata(self):
        data=io.BytesIO()
        with tarfile.open(fileobj=data,mode="w",format=tarfile.PAX_FORMAT) as archive:
            item=tarfile.TarInfo("source.py");item.size=0
            item.pax_headers={"SCHILY.xattr.user.test":"unsupported"}
            archive.addfile(item)
        root,path,_=self.fixture(files=[("source.py",b"")],raw=data.getvalue())
        self.refused(path,root/"out")

    def test_archive_and_file_count_limits(self):
        root,path,_=self.fixture()
        for kw in [{"archive_limit":512},{"file_limit":0},{"archive_limit":-1}]:
            with self.subTest(kw=kw),self.assertRaises(subject.ValidationError):
                subject.materialize(path,root/"out",**kw)
            self.assertFalse((root/"out").exists())

    def test_destination_requires_existing_parent(self):
        root,path,_=self.fixture();self.refused(path,root/"absent"/"out")
        self.assertFalse((root/"absent").exists())

    def test_reparse_and_symlink_stat_detection(self):
        self.assertTrue(subject.unsafe_directory_stat(SimpleNamespace(st_mode=stat.S_IFDIR,st_file_attributes=0x400)))
        self.assertTrue(subject.unsafe_directory_stat(SimpleNamespace(st_mode=stat.S_IFLNK)))
        self.assertFalse(subject.unsafe_directory_stat(SimpleNamespace(st_mode=stat.S_IFDIR)))

    def test_real_symlink_ancestor_if_permitted(self):
        root,path,_=self.fixture();real=root/"real";real.mkdir();link=root/"link"
        try: link.symlink_to(real,target_is_directory=True)
        except OSError as exc: self.skipTest(f"Host cannot create symlink: {exc.winerror if hasattr(exc,'winerror') else exc.errno}")
        with self.assertRaises(subject.ValidationError): subject.materialize(path,link/"out")
        self.assertFalse((real/"out").exists())

    def test_cli_exit_codes_and_no_execution(self):
        root,path,m=self.fixture(files=[("payload.py",b"raise RuntimeError('must not execute')\n")])
        command=[sys.executable,str(HERE/"materialize_run_inputs.py"),"--manifest",str(path),"--verify-only"]
        good=subprocess.run(command,capture_output=True,text=True,timeout=15)
        self.assertEqual(good.returncode,0,good.stderr)
        self.assertEqual(json.loads(good.stdout)["status"],"verified")
        m["source_snapshot"]["sha256"]="0"*64;self.rewrite(path,m)
        bad=subprocess.run(command,capture_output=True,text=True,timeout=15)
        self.assertEqual(bad.returncode,2)
        self.assertEqual(json.loads(bad.stderr)["status"],"refused")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path,required=True)
    args=parser.parse_args()
    if args.report.exists(): raise SystemExit("Refusing existing report")
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(MaterializeTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    report={"tests_run":result.testsRun,"successful":result.wasSuccessful(),
            "failures":[str(t) for t,_ in result.failures],"errors":[str(t) for t,_ in result.errors],
            "skipped":[{"test":str(t),"reason":reason} for t,reason in result.skipped],
            "fixtures_retained_at":str(WORK),
            "helper_sha256":sha((HERE/"materialize_run_inputs.py").read_bytes()),
            "test_source_sha256":sha(Path(__file__).read_bytes()),
            "python":sys.version,"network_or_gpu_used":False}
    with args.report.open("x",encoding="utf-8") as stream: json.dump(report,stream,indent=2)
    raise SystemExit(0 if result.wasSuccessful() else 1)
