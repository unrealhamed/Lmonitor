import os
import sys

# Also works when Windows starts this file directly (the admin relaunch does
# that): put the project folder on the import path first.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

if __name__ == "__main__":
    if "--job" in sys.argv:                 # 1.45.0: a rare job of the core, without a window (and without loading Qt)
        from lmonitor.jobs import run
        raise SystemExit(run(sys.argv))
    if "--gpu-load" not in sys.argv:        # 1.45.0: the part that is always on is LmonitorCore.exe
        from lmonitor.launcher import hand_over
        if hand_over(sys.argv[1:]):
            raise SystemExit(0)
    from lmonitor.qt.app import main
    raise SystemExit(main())
