"""Optional native tray launcher. The dashboard itself remains dependency-free."""
import threading

from .core import Repo, RewindError
from .webui import LOCK, make_server, open_window


def snapshot(repo):
    with LOCK:
        if not repo.head() or not repo.branch() or repo.operation_in_progress():
            raise RewindError("Choose an active branch with a commit and no operation in progress.")
        return repo.snapshot("Tray snapshot")


def run(paths, backend, image):
    repos = [Repo(path) for path in paths]
    server, token = make_server(repos[0], paths[1:])
    base = "http://127.0.0.1:%d/?t=%s" % (server.server_address[1],token)
    item = backend.MenuItem

    def project_menu(i, repo):
        def launch():
            open_window(base+"&project=%d&widget=1" % i, True)

        def save(icon):
            try:
                snapshot(repo)
                message = "Saved files in "+repo.top
            except (RewindError,OSError) as exc:
                message = str(exc)
            if icon.HAS_NOTIFICATION:
                icon.notify(message,"Git Rewind")
            else:
                launch()

        return item(repo.top,backend.Menu(item("Open widget",launch),
                                         item("Save snapshot from disk",save)))

    menu=backend.Menu(item("Open dashboard",lambda:open_window(base),default=True),
                      *[project_menu(i,r) for i,r in enumerate(repos)],
                      item("Quit",lambda icon:icon.stop()))
    icon=backend.Icon("git-rewind",image,"Git Rewind",menu=menu)
    worker=threading.Thread(target=server.serve_forever,daemon=True)
    worker.start()
    try:
        icon.run()
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def main(paths=None):
    try:
        import pystray
        from PIL import Image, ImageDraw
    except ImportError:
        raise RewindError("Install git-rewind[tray] in a desktop session with a system tray.")
    if not paths:
        from tkinter import Tk, filedialog, messagebox
        root=Tk()
        root.withdraw()
        paths=[]
        try:
            while True:
                directory=filedialog.askdirectory(title="Choose a trusted Git project")
                if not directory:
                    break
                try:
                    path=Repo(directory).top
                except RewindError as exc:
                    messagebox.showerror("Git Rewind",str(exc))
                    continue
                if path not in paths:
                    paths.append(path)
                if not messagebox.askyesno("Git Rewind","Add another project to this dashboard?"):
                    break
        finally:
            root.destroy()
    if paths:
        image=Image.new("RGBA",(64,64),(255,87,44,255))
        draw=ImageDraw.Draw(image)
        for x in (8,32):
            draw.polygon([(x,32),(x+22,15),(x+22,49)],fill="#191d1b")
        run(paths,pystray,image)
    return 0
