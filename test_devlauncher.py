import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import devlauncher as d


class LauncherTests(unittest.TestCase):
    def test_delete_rollback(self):
        con = self.app.con
        con.commit()
        con.execute("CREATE TRIGGER stop BEFORE DELETE ON projects BEGIN SELECT RAISE(ABORT, 'stop'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.app.delete_project(self.p)
        self.assertFalse(con.in_transaction)
        self.assertTrue(self.app.fetch_commands(self.p["id"]))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for key, val in [('DATA_DIR', self.root), ('DB_PATH', self.root/'test.db')]:
            self.enterContext(patch.object(d, key, val))
        self.dialog = self.enterContext(patch.object(d, 'messagebox'))
        self.dialog.askyesno.return_value = True
        self.ask = self.enterContext(patch.object(d.simpledialog, 'askstring'))
        self.app = a = d.App()
        a.withdraw()
        self.addCleanup(a.destroy)
        self.addCleanup(a.con.close)
        self.enterContext(patch.object(a, '_render_git'))
        for n in ["A's [demo]", "B"]:
            (self.root/n).mkdir()
            a.con.execute("insert into projects(name,path,tags) values(?,?,?)",
                          (n, str(self.root/n), 'match'))
        a.search_var.set('match')
        self.p = a.fetch_projects()[0]
        self.ask.side_effect = ['build', 'echo ok']
        a.add_command(self.p)
        self.cmd = a.fetch_commands(1)[0]

    @patch('devlauncher.subprocess.Popen')
    def test_filter_and_stale_command(self, start):
        a = self.app
        self.ask.side_effect = ['A', '', '']
        with patch.object(a, '_render_detail', wraps=a._render_detail) as render:
            a.edit_project(self.p)
            self.assertEqual(render.call_args.args[0]['id'], 2)
        self.assertEqual(a.selected_id, 2)
        self.assertFalse(a.run_command(self.cmd))
        start.assert_not_called()
        a.search_var.set('nothing')
        self.assertIsNone(a.selected_id)
        self.assertFalse(a.run_command(self.cmd))
        start.assert_not_called()

    @patch('devlauncher.subprocess.Popen')
    def test_confirm_and_history(self, start):
        a = self.app
        self.dialog.askyesno.return_value = False
        a.run_command(self.cmd)
        start.assert_not_called()
        self.dialog.askyesno.return_value = True
        self.assertTrue(a.run_command(self.cmd))
        self.assertIn(self.p['path'], self.dialog.askyesno.call_args.args[1])
        self.assertEqual(start.call_args.kwargs['cwd'], self.p['path'])
        self.assertEqual(a.fetch_commands(1)[0]['count'], 1)
        a.search_var.set(str(self.root/'B'))
        a.show_frequent_commands()
        win = next(w for w in a.winfo_children() if isinstance(w, d.tk.Toplevel))
        a.run_frequent('echo ok', 2, win)
        self.assertEqual(start.call_args.kwargs['cwd'], str(self.root/'B'))
        self.assertEqual(a.con.execute('select execute_count from commands where id=2').fetchone()[0], 2)

    @patch('devlauncher.subprocess.Popen')
    def test_tool_path(self, start):
        self.app.open_powershell(self.p)
        self.assertEqual(start.call_args.kwargs['cwd'], self.p['path'])
        self.assertNotIn('-Command', start.call_args.args[0])
        start.reset_mock()
        Path(self.p['path']).rmdir()
        self.app.run_command(self.cmd)
        start.assert_not_called()

    def test_edit_backup_delete(self):
        a = self.app
        self.assertTrue(a.fetch_projects()[0]['updated_at'])
        self.ask.side_effect = ['edited', 'echo edited']
        a.edit_command(1)
        self.assertEqual(a.fetch_commands(1)[0]['command'], 'echo edited')
        backup = self.root/'copy.db'
        with patch.object(d.filedialog, 'asksaveasfilename', return_value=str(backup)):
            a.backup()
        con = sqlite3.connect(backup)
        self.assertEqual(con.execute('pragma integrity_check').fetchone()[0], 'ok')
        self.assertEqual(con.execute('select name from commands').fetchone()[0], 'edited')
        con.close()
        a.delete_project(self.p)
        self.assertTrue(Path(self.p['path']).is_dir())
        self.assertFalse(a.fetch_commands(1))

    def test_git_stale(self):
        a = self.app
        a.git_results.put((a.git_version-1, {}))
        with patch.object(a, '_show_git') as show:
            a._poll_git()
            show.assert_not_called()
        with patch.object(d.shutil, 'which', return_value=None):
            self.assertFalse(d.git_info(self.root)['available'])


if __name__ == '__main__':
    unittest.main()
