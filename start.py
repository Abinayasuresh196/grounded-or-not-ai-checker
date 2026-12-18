import subprocess
import sys
import os
import signal

ROOT = os.path.dirname(os.path.abspath(__file__))
FRONTEND = os.path.join(ROOT, "frontend")


def main():
    print("Starting Grounded or Not — backend + frontend ...")

    backend = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT)
    frontend = subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND, shell=True)

    def cleanup(signum=None, frame=None):
        print("\nShutting down backend and frontend ...")
        frontend.terminate()
        backend.terminate()
        sys.exit(0)

    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)

    backend.wait()
    frontend.wait()


if __name__ == "__main__":
    main()
