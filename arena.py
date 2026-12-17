"""Local organizer for the Chinese AI edition. No online dependencies."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if (ROOT / "_guard_vault/guard_state.json").exists():
    sys.exit("经典对局正在运行或尚未还原。请先正常结束，再启动竞技场。")
sys.path.insert(0, str(ROOT / "src"))
from tm_board import board
from tm_engine import ENGINE_VERSION, Engine
from tm_series import MODES, schedule
from tm_storage import atomic_write, json_bytes


def seat(folder, i, j):
    return folder / f"R{i + 1:02}" / f"S{j + 1:02}"


def create(folder, series):
    folder.mkdir(parents=True, exist_ok=False)
    atomic_write(folder / "series.json", json_bytes(series))
    refresh(folder, series)


def refresh(folder, series):
    rows, links = {}, {}
    for i in range(len(series["rounds"])):
        for j in range(len(series["players"])):
            reports = seat(folder, i, j) / "src/data/reports"
            files = list((reports / "JSON Reports").glob("*.json"))
            for file in files:
                try:
                    value = json.loads(file.read_bytes())
                except (ValueError, OSError):
                    value = None
                rows.setdefault((i, j), []).append(value)
                html = reports / "HTML Reports" / (file.stem + ".html")
                if html.is_file() and len(files) == 1:
                    links[i, j] = html.relative_to(folder).as_posix()
    output = folder / "index.html"
    atomic_write(output, board(series, rows, links).encode("utf8"))
    return output


def environment(s, i, j):
    scenario = s["rounds"][i]
    return dict(
        os.environ,
        TM_ARENA=s["id"],
        TM_ROUND=str(i + 1),
        TM_SEED=str(scenario["seed"]),
        TM_ROLL_INDEX=str(scenario["index"]),
        TM_TRADER=s["players"][j],
        TM_EVENTS="0" if s["mode"] == "practice" else "1",
        TM_FR="0",
        TM_SLOT="0",
        TM_ASSIST="0",
        TM_TAIL_SPEED="1",
        TM_GRACE="12",
        TM_IDLE_ABORT="0",
    )


def recorded(dest):
    data = dest / "src/data"
    return (
        (data / "session.json").exists()
        or (dest / "_guard_vault/guard_state.json").exists()
        or (data / "reports").exists()
        or (data / ".running").exists()
    )


def play(folder, s, i, j, headless=False):
    if s["demo"] or s["version"] != ENGINE_VERSION:
        raise ValueError("演示或其他版本的赛程不能启动实赛。")
    if not 0 <= i < len(s["rounds"]) or not 0 <= j < len(s["players"]):
        raise ValueError("轮次或席位越界。")
    dest = seat(folder, i, j)
    env = environment(s, i, j)
    port = int(env.get("TM_PORT") or 8734)
    if not 1 <= port <= 65535:
        raise ValueError("TM_PORT 必须在 1 至 65535 之间。")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
    if recorded(dest):
        raise ValueError("该席位已有存档或战报，不能覆盖。")
    # Matches keep independent sessions, guard vaults, scratchpads and reports.
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("run.py", "guard.py", "AGENTS.md"):
        shutil.copy2(ROOT / name, dest / name)
    shutil.copytree(
        ROOT / "src",
        dest / "src",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("data", "__pycache__", "*.log", "hugewave.wav"),
    )
    binary = Path("viewer-cs/TokensWatch/bin/Release/net8.0-windows")
    if not headless and (ROOT / binary).is_dir():
        shutil.copytree(
            ROOT / binary, dest / binary, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.pdb")
        )
    print(f"第 {i + 1} 轮　{s['players'][j]}　端口 {env.get('TM_PORT', 8734)}", flush=True)
    print(
        "Agent 先 POST /challenge/decline，再 POST /roll/stop。计划可选，结束用 POST /quit。",
        flush=True,
    )
    try:
        cmd = [sys.executable, "run.py"] + (["--headless"] if headless else [])
        return subprocess.call(cmd, cwd=dest, env=env)
    finally:
        print(refresh(folder, s))


def simulate(home, policy):
    """Two deterministic examples driven only by published quotes."""
    game = Engine(str(home), simulated=True)
    game.challenge_decline()
    game.roll_stop()
    game.submit_plan(dict(max_exposure=1800000, max_borrow=0, max_stake=0, hit_probability=0.1))
    pair = "FROST/CORE"
    last = game.state()["prices"][pair]["price"]
    for t in range(120):
        if t % 24 == 0:
            if t:
                game.close_all()
            current = game.state()["prices"][pair]["price"]
            side = "LONG" if (current >= last) == (policy == 0) else "SHORT"
            game.scratch_append(
                f"上个观察价 {last:.3f}，当前 {current:.3f}。尝试{'做多' if side == 'LONG' else '做空'} 6 手。"
            )
            game.open_position(pair, side, 6, 5)
            last = current
        if game.tick()["finished"]:
            return
    game.quit_session()


def demo(folder):
    s = schedule(["顺势-示例-脚本", "逆向-示例-脚本"], 3, "standard", demo=True)
    for scenario, seed in zip(s["rounds"], [8, 32, 57]):
        scenario["seed"] = seed
    create(folder, s)
    for i in range(3):
        for j in range(2):
            env = environment(s, i, j)
            env["TM_MUTE"] = "1"
            subprocess.run(
                [
                    sys.executable,
                    __file__,
                    "_example",
                    str(seat(folder, i, j) / "src/data"),
                    str(j),
                ],
                env=env,
                check=True,
            )
        refresh(folder, s)
    print(folder / "index.html")


def wizard():
    base = ROOT / "seasons"
    while True:
        print("\nTOKENS  /  多局竞技场     输入 0 退出")
        old = sorted(base.glob("*/series.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for n, p in enumerate(old, 1):
            print(f"  {n}   {p.parent.name}")
        action = input("N 新建　D 生成演示　输入编号继续赛程 > ").strip().lower()
        if action == "0":
            return 0
        if action == "n":
            mode = {"1": "practice", "2": "standard", "3": "crisis"}.get(
                input("1 入门练习　2 综合赛　3 危机赛 > ").strip()
            )
            if not mode:
                continue
            count = 1 if mode == "practice" else int(input("局数 3 / 5 / 10 > "))
            players = (
                input("参赛标识（模型名-思考强度-平台，多人用逗号隔开）> ")
                .replace("，", ",")
                .split(",")
            )
            s = schedule(players, count, mode)
            folder = base / (MODES[mode] + "-" + s["id"][:8])
            create(folder, s)
        elif action == "d":
            folder = base / "脚本演示"
            if not folder.exists():
                demo(folder)
            webbrowser.open((folder / "index.html").as_uri())
            continue
        elif action.isdigit() and 1 <= int(action) <= len(old):
            folder = old[int(action) - 1].parent
            s = json.loads((folder / "series.json").read_bytes())
        else:
            continue
        while True:
            output = refresh(folder, s)
            print(f"\n{folder.name}　{output}")
            pending = []
            for i in range(len(s["rounds"])):
                for j, name in enumerate(s["players"]):
                    if not s["demo"] and not recorded(seat(folder, i, j)):
                        pending.append((i, j))
                        print(f"{len(pending)}　R{i + 1:02}　{name}")
            action = input("V 打开榜单　0 返回　确认 Agent 已就绪后输入待赛编号 > ").strip().lower()
            if action == "0":
                break
            if action == "v":
                webbrowser.open(output.as_uri())
            elif action.isdigit() and 1 <= int(action) <= len(pending):
                try:
                    play(folder, s, *pending[int(action) - 1])
                except (OSError, ValueError) as exc:
                    print("席位启动失败，请检查端口或存档。", exc)


def main():
    if len(sys.argv) == 1:
        return wizard()
    if sys.argv[1] == "_example":
        if not os.environ.get("TM_ARENA"):
            raise ValueError("请使用 demo 创建演示。")
        return simulate(Path(sys.argv[2]), int(sys.argv[3]))
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    for name in ["new", "play", "board", "demo"]:
        sub = cmd.add_parser(name)
        sub.add_argument("folder", type=Path)
        if name == "new":
            sub.add_argument("--players", required=True, nargs="+")
            sub.add_argument("--rounds", type=int, choices=[3, 5, 10], default=3)
            sub.add_argument("--mode", choices=MODES, default="standard")
        if name == "play":
            sub.add_argument("round", type=int)
            sub.add_argument("seat", type=int)
            sub.add_argument("--headless", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.command == "demo":
        return demo(folder)
    if args.command == "new":
        create(
            folder, schedule(args.players, 1 if args.mode == "practice" else args.rounds, args.mode)
        )
        print(folder / "index.html")
        return
    s = json.loads((folder / "series.json").read_bytes())
    if args.command == "play":
        return play(folder, s, args.round - 1, args.seat - 1, args.headless)
    print(refresh(folder, s))


if __name__ == "__main__":
    # Redirected Windows streams may default to cp1252 even for Chinese paths.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except (ValueError, OSError, EOFError, subprocess.CalledProcessError) as exc:
        sys.exit(f"无法执行：{exc}")
