try:
    import pygame as pg
except ImportError:
    pg = None


def need_pygame():
    """pygame이 없는 PC: 물어보고 pygame-ce를 설치한 뒤 이어서 게임을 연다. 못 깔면 방법을 알려 주고 끝낸다.
    pygame-ce는 pygame과 쓰는 법이 같고 Python 3.10~3.15 모두 설치 파일이 있다 (원래 pygame은 3.14부터 없다)."""
    import importlib, site, subprocess, sys, threading, time
    command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary", "pygame-ce"]
    manual = f'"{sys.executable}" -m pip install pygame-ce'
    quiet = dict(capture_output=True, text=True, encoding="utf-8", errors="replace",
                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))  # 윈도우에서 검은 창이 번쩍이지 않게
    result = []

    def install():
        if subprocess.run([sys.executable, "-m", "pip", "--version"], **quiet).returncode:
            subprocess.run([sys.executable, "-m", "ensurepip", "--upgrade"], **quiet)  # pip가 빠진 파이썬
        done = subprocess.run(command, **quiet)
        if done.returncode and sys.prefix == sys.base_prefix:  # 관리자 권한이 필요한 폴더에 깔린 파이썬 (가상환경은 --user 불가)
            done = subprocess.run(command + ["--user"], **quiet)
        result.append(done)

    ask = "이 게임은 pygame이 있어야 실행됩니다.\n\n지금 pygame-ce(약 10MB)를 설치하고 바로 시작할까요?\n인터넷 연결이 필요하고 30초쯤 걸립니다."
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
    except Exception:  # 창을 띄울 수 없는 환경: 명령 창으로 묻는다
        root = None
    if root is None:
        print(ask)
        agree = input("설치할까요? (Y/n) ").strip().lower() in ("", "y", "yes", "예", "ㅛ")
        if agree:
            print("pygame-ce 설치 중...")
            install()
    else:
        agree = messagebox.askyesno("취업 서바이벌", ask)
        if agree:
            wait = tk.Toplevel(root)
            wait.title("취업 서바이벌")
            wait.resizable(False, False)
            wait.protocol("WM_DELETE_WINDOW", lambda: None)  # 설치 도중에는 닫히지 않게
            tk.Label(wait, text="pygame-ce 설치 중입니다... (30초쯤 걸려요)", padx=36, pady=24).pack()
            job = threading.Thread(target=install, daemon=True)
            job.start()
            while job.is_alive():
                root.update()
                time.sleep(.05)
            wait.destroy()
    importlib.invalidate_caches()
    site.addsitedir(site.getusersitepackages())  # --user로 처음 깔면 이 폴더가 아직 경로에 없다
    try:
        import pygame  # noqa: F401  설치됐는지 확인만
        if root is not None:
            root.destroy()
        return
    except ImportError:
        pass
    fail = ("pygame을 설치하지 못했습니다." if agree else "pygame 없이는 실행할 수 없습니다.") + \
        "\n\n명령 프롬프트(cmd)에서 아래 한 줄을 실행한 뒤 이 파일을 다시 열어 주세요.\n\n" + manual
    why = result[-1].stderr.strip().splitlines()[-1:] if result else []
    if why:
        fail += "\n\n(오류: " + why[0][:160] + ")"
    print(fail)
    if root is not None:
        messagebox.showerror("취업 서바이벌", fail)
        root.destroy()
    else:
        input("\nEnter를 누르면 창이 닫힙니다.")
    raise SystemExit(1)


if pg is None:
    need_pygame()
    import pygame as pg
