import http.client
import json
import os
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from git_rewind import cli, studio, tray
from git_rewind.core import Repo, RewindError
from git_rewind.guard import guarded, simulate
from git_rewind.webui import make_server


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.d=self.root/"demo repo"
        self.d.mkdir()
        subprocess.run(["git","init","-qb","main"],cwd=self.d,check=True)
        self.repo=Repo(str(self.d))
        self.git=self.repo.git
        self.git("config","user.email","local@example.org")
        self.git("config","user.name","Tester")
        self.git("config","core.autocrlf","false")
        self.path=self.d/"note.txt"
        self.a=self.commit("first")
        self.b=self.commit("second")

    def commit(self,text):
        self.path.write_text(text+"\n",encoding="utf-8")
        self.git("add","-A")
        self.git("commit","-qm",text)
        return self.repo.head()

    def state(self):
        return (self.repo.head(),self.repo.branch(),self.git("ls-files","-s"),
                self.git("status","--porcelain"),self.repo.points(),self.path.read_bytes())

    def diverge(self):
        self.git("switch","-qc","other",self.a)
        self.commit("competing")
        self.git("switch","-q","main")

    def test_machine_history_project_tree_and_exact_text(self):
        sub=self.d/"sub dir"
        sub.mkdir()
        (sub/"café.txt").write_bytes(b"  start\r\nend\n")
        head=self.commit("third")
        history=studio.inspect(self.repo,dict(tool="history"),[])
        self.assertEqual([c["sha"] for c in history["commits"]],[head,self.b,self.a])
        files=list(studio.inventory(self.repo,head))
        self.assertEqual(len(files),2)
        self.assertEqual(studio.blob(self.repo,files[1]["id"]),"  start\r\nend\n")
        self.assertEqual(len(list(studio.inventory(self.repo,self.a))),1)
        with self.assertRaises(RewindError):
            studio.blob(self.repo,"--help")

    def test_airbag_hard_reset_recover_untracked_and_edits(self):
        self.path.write_text("my edits")
        draft=self.d/"draft"
        draft.write_text("untracked")
        self.assertEqual(cli.main(["-C",str(self.d),"guard","-y","reset","--hard","HEAD~1"]),0)
        self.assertEqual(self.repo.head(),self.a)
        point=self.repo.points()[0]
        self.assertEqual(point["head"],self.b)
        self.assertIn("Airbag",point["reason"])
        draft.unlink()
        self.repo.restore_point(point)
        self.assertEqual(self.repo.head(),self.b)
        self.assertEqual(self.path.read_text(),"my edits")
        self.assertEqual(draft.read_text(),"untracked")

    def test_clean_airbag_recovers_deleted_file(self):
        (self.d/"draft").write_text("valuable")
        self.assertEqual(guarded(self.repo,["clean","-fd"],lambda p:True),0)
        self.assertFalse((self.d/"draft").exists())
        self.repo.restore_point(self.repo.points()[0])
        self.assertEqual((self.d/"draft").read_text(),"valuable")

    def test_guard_aborts_on_decline_failed_backup_staging_or_stale_head(self):
        cmd=["reset","--hard","HEAD~1"]
        guarded(self.repo,cmd,lambda p:False)
        with patch.object(self.repo,"snapshot",side_effect=RewindError("storage full")):
            with self.assertRaises(RewindError):
                guarded(self.repo,cmd,lambda p:True)
        self.assertEqual(self.repo.head(),self.b)
        with self.assertRaises(RewindError):
            guarded(self.repo,cmd,lambda p:self.commit("new"))
        self.path.write_text("staged")
        self.git("add",".")
        with self.assertRaises(RewindError):
            guarded(self.repo,cmd,lambda p:True)
        self.assertEqual(self.git("show",":note.txt"),"staged")
        self.assertFalse(self.repo.points())

    def test_simulator_does_not_mutate(self):
        self.diverge()
        self.path.write_text("edited")
        (self.d/"new").write_text("value")
        before=self.state()
        for words in ("git reset --hard HEAD~1","reset --mixed HEAD^","reset --soft HEAD~1",
                      "switch other","rebase other","cherry-pick other","clean -fd","merge other"):
            plan=simulate(self.repo,words.split())
            self.assertTrue(plan["summary"])
            self.assertEqual(self.state(),before)
        self.assertIn("new",simulate(self.repo,["clean","-fd"])["files"])
        self.assertIn("note.txt",simulate(self.repo,["reset","--hard","HEAD~1"])["files"])
        for words in ("push --force","-c foo","reset --hard --help","clean -fdx","switch --detach","merge a;b"):
            with self.assertRaises(RewindError):
                simulate(self.repo,words.split())

    def test_merge_conflict_and_panic(self):
        self.diverge()
        plan=simulate(self.repo,["merge","other"])
        self.assertTrue(any("Conflicts predicted" in n or "unavailable" in n for n in plan["notes"]))
        self.git("merge","other",check=False)
        stages=studio.conflicts(self.repo)[0]["stages"]
        self.assertEqual([studio.blob(self.repo,stages[k]).strip() for k in "123"],
                         ["first","second","competing"])
        self.assertIn("unresolved"," ".join(studio.panic(self.repo)["advice"]))
        self.assertEqual(self.git("diff","--name-only","--diff-filter=U"),"note.txt")

    def test_graph_and_story(self):
        self.git("switch","-qc","feature")
        (self.d/"added").write_text("hello")
        self.commit("topic")
        self.git("switch","-q","main")
        self.git("merge","--no-ff","-m","merge topic","feature")
        rows=studio.graph(self.repo)
        self.assertEqual(len(rows[0]["parents"]),2)
        self.assertIn("feature",str(rows))
        self.assertIn("added",studio.story(self.repo,self.repo.head())["text"])
        self.assertIn("Started",studio.story(self.repo,self.a)["text"])

    def test_search_deleted_and_reflog_only(self):
        (self.d/"old file").write_text("Rare Phrase")
        self.commit("add file")
        (self.d/"old file").unlink()
        self.commit("deleted")
        self.commit("unreachable treasure")
        self.git("reset","--hard","HEAD~1")
        hits=studio.search(self.repo,"rare phrase",False)["hits"]
        self.assertEqual(hits[0]["path"],"old file")
        lost=studio.search(self.repo,"unreachable treasure",False)["hits"]
        self.assertTrue(lost)
        self.assertIn("treasure",studio.blob(self.repo,lost[0]["id"]))

    def test_search_stashed_and_dropped_new_file(self):
        (self.d/"draft.txt").write_text("stash-only-text")
        self.git("stash","push","-u","-m","new file")
        self.assertTrue(studio.search(self.repo,"stash-only-text",False)["hits"])
        self.git("stash","drop")
        hits=studio.search(self.repo,"stash-only-text",True)["hits"]
        self.assertTrue(hits)
        self.assertEqual(hits[0]["path"],"draft.txt")

    def test_repository_health(self):
        (self.d/"big").write_bytes(b"x"*5242880)
        self.commit("large")
        (self.d/".env").write_text("this must never appear in health results")
        env={"GIT_COMMITTER_DATE":"2005-01-01T00:00:00Z"}
        old=self.git("commit-tree","HEAD^{tree}","-m","ancient",env=env)
        self.git("branch","old",old)
        findings=str(studio.health(self.repo))
        for label in (".env","old ·","big ·"):
            self.assertIn(label,findings)
        self.assertNotIn("never appear",findings)

    def test_dashboard_and_authenticated_api(self):
        other=self.root/"second"
        subprocess.run(["git","init","-qb","feature",str(other)],check=True)
        server,token=make_server(self.repo,[str(other)])
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def request(tool=None,project="0",auth=token,**kw):
            conn=http.client.HTTPConnection(*server.server_address,timeout=10)
            conn.request("POST" if tool else "GET","/api/inspect" if tool else "/api/state",
                         json.dumps(dict(tool=tool,**kw)) if tool else None,
                         {"X-Token":auth,"X-Project":project})
            res=conn.getresponse()
            body=json.loads(res.read())
            conn.close()
            return res.status,body

        self.assertEqual(request("projects",auth="wrong")[0],403)
        self.assertEqual(len(request("projects")[1]["rows"]),2)
        self.assertEqual(request(project="1")[1]["branch"],"feature")
        self.assertEqual(request(project="../")[0],400)
        self.assertEqual(request("simulate",command="git push")[0],400)
        self.assertEqual(request("blob",id="bad")[0],400)
        for tool in ("panic","history","story","graph","tree","health","conflicts","simulate","search"):
            code,body=request(tool,sha=self.b,command="git reset HEAD~1",query="first")
            self.assertEqual(code,200,(tool,body))

    def test_tray_uses_real_snapshot_and_stops_server(self):
        backend=Mock()
        backend.MenuItem.side_effect=lambda title,callback,**kwargs:(title,callback)
        backend.Menu.side_effect=lambda *items:items
        icon=backend.Icon.return_value
        def interact():
            menu=backend.Icon.call_args.kwargs["menu"]
            menu[1][1][1][1](icon)
            self.assertIn("Tray",self.repo.points()[0]["reason"])
            menu[-1][1](icon)
        icon.run.side_effect=interact
        tray.run([str(self.d)],backend,object())
        icon.stop.assert_called_once()

    def test_airbag_snapshot_of_empty_tree_restores_deletion(self):
        self.path.unlink()
        guarded(self.repo,["reset","--hard","HEAD~1"],lambda p:True)
        self.repo.restore_point(self.repo.points()[0])
        self.assertEqual(self.repo.head(),self.b)
        self.assertFalse(self.path.exists())

    def test_guard_switch_merge_rebase_cherry_pick(self):
        self.git("branch","side")
        for cmd in (["switch","side"],["switch","main"],["merge","side"],["rebase","side"]):
            self.assertEqual(guarded(self.repo,cmd,lambda p:True),0)
        self.git("switch","side")
        sha=self.commit("pick this")
        self.git("switch","main")
        self.assertEqual(guarded(self.repo,["cherry-pick",sha],lambda p:True),0)
        self.assertEqual(self.path.read_text().strip(),"pick this")
        self.assertEqual(len(self.repo.points()),5)

    def test_content_search_ignores_binary_and_validates_inputs(self):
        (self.d/"image").write_bytes(b"\x00word")
        sha=self.commit("normal")
        files=list(studio.inventory(self.repo,sha))
        obj=next(f["id"] for f in files if f["path"]=="image")
        with self.assertRaises(RewindError):
            studio.blob(self.repo,obj)
        self.assertFalse(studio.search(self.repo,"word",False)["hits"])
        for q in ("",None,"bad\nquery"):
            with self.assertRaises(RewindError):
                studio.search(self.repo,q,False)

    def test_failed_reset_keeps_preflight_checkpoint(self):
        self.path.write_text("precious")
        self.assertEqual(cli.main(["-C",str(self.d),"--last","-y"]),1)
        point=self.repo.points()[0]
        self.assertEqual(self.git("show",point["snap"]+":note.txt"),"precious")
        self.assertEqual(self.repo.head(),self.b)

    def test_redo_uses_this_branch_even_if_another_has_a_newer_point(self):
        self.repo.snapshot("main checkpoint")
        self.git("switch","-qc","second")
        self.repo.snapshot("other checkpoint")
        self.git("switch","-q","main")
        self.commit("later")
        self.assertEqual(cli.main(["-C",str(self.d),"redo","-y"]),0)
        self.assertEqual(self.repo.head(),self.b)

    def test_refuse_branch_change_during_confirmation(self):
        def switch(*args):
            self.git("switch","-qc","third")
            return True
        with patch.object(cli,"ask",side_effect=switch):
            self.assertEqual(cli.main(["-C",str(self.d),"--last"]),1)
        self.assertEqual(self.repo.position(),("third",self.b))
        self.assertFalse(self.repo.points())

    def test_reject_staged_only_version_before_destructive_reset(self):
        self.path.write_text("first draft")
        self.git("add",".")
        self.path.write_text("second draft")
        before=self.state()
        self.assertEqual(cli.main(["-C",str(self.d),"--last","--hard","-y"]),1)
        self.assertEqual(self.state(),before)
        self.assertEqual(self.git("show",":note.txt"),"first draft")

    def test_preserve_ignored_file_obstructing_hard_reset(self):
        config=self.d/"local.cfg"
        config.write_text("tracked")
        old=self.commit("config")
        config.unlink()
        (self.d/".gitignore").write_text("local.cfg\n")
        self.commit("remove config")
        config.write_text("private")
        with self.assertRaisesRegex(RewindError,"ignored"):
            guarded(self.repo,["reset","--hard",old],lambda p:True)
        self.assertEqual(cli.main(["-C",str(self.d),"--last","--hard","-y"]),1)
        self.assertEqual(config.read_text(),"private")
        self.assertFalse(self.repo.points())

    def test_clean_rechecks_new_files_after_confirmation(self):
        def approve(plan):
            (self.d/"late.txt").write_text("new")
            return True
        with self.assertRaisesRegex(RewindError,"plan changed"):
            guarded(self.repo,["clean","-fd"],approve)
        self.assertTrue((self.d/"late.txt").exists())

    def test_snapshot_reason_cannot_change_saved_position(self):
        self.repo.snapshot("message\nhead: "+self.a+"\nbranch: other")
        point=self.repo.points()[0]
        self.assertEqual(point["head"],self.b)
        self.assertEqual(point["branch"],"main")
        self.assertNotIn("\n",point["reason"])

    def test_negative_prune_never_removes_a_point(self):
        self.repo.snapshot("keep")
        before=self.repo.points()
        with self.assertRaises(RewindError):
            self.repo.prune(-1)
        self.assertEqual(self.repo.points(),before)

    def test_same_named_tag_does_not_hide_branch(self):
        self.git("tag","main",self.a)
        self.assertEqual(self.repo.branch(),"main")
        self.assertEqual(self.repo.timeline()[0]["sha"],self.b)

    def test_refuse_expired_point_before_reset(self):
        self.repo.snapshot()
        point=self.repo.points()[0]
        self.repo.prune(0)
        self.commit("fresh")
        before=self.state()
        with self.assertRaises(RewindError):
            self.repo.restore_point(point)
        self.assertEqual(self.state(),before)
