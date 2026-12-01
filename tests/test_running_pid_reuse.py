"""재부팅 뒤 서버 PID를 다른 사용자 프로세스가 받아도 running()이 포트로 실제 실행 여부를 가리는지 확인해요.
실행: python3 -I tests/test_running_pid_reuse.py [payload/office.py 경로]
서버를 실행하지 않고 임시 상태 폴더와 로컬 소켓만 사용해요.
"""
import importlib.util, json, os, socket, sys, tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="office-running-") as tmp:
    for key in list(os.environ):
        if key.startswith("OFFICE_"):
            del os.environ[key]
    os.environ.update(OFFICE_DIR=tmp, OFFICE_AS="codex")
    src = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "payload" / "office.py")
    spec = importlib.util.spec_from_file_location("office_running_test", src)
    o = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(o)
    assert o.D.is_relative_to(tmp), o.D
    o.D.mkdir(parents=True, exist_ok=True)
    f = o.D / "server.json"

    def free_port():   # 바로 닫아서 연결이 거부되는 포트
        s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

    listener = socket.socket(); listener.bind(("127.0.0.1", 0)); listener.listen(8)
    open_port = listener.getsockname()[1]
    real_kill, real_conn = o.os.kill, o.socket.create_connection

    def kill_with(exc):
        def k(pid, sig):
            if exc: raise exc
        return k

    def timeout_conn(*a, **kw):
        raise socket.timeout("timed out")

    cases = [   # 이름, kill 동작, 포트, 연결 함수, 살아 있다고 봐야 하는지
        ("권한없음+닫힘(PID 재사용)", kill_with(PermissionError(1, "denied")), free_port(), None, False),
        ("권한없음+열림", kill_with(PermissionError(1, "denied")), open_port, None, True),
        ("권한없음+시간초과", kill_with(PermissionError(1, "denied")), open_port, timeout_conn, True),
        ("PID없음", kill_with(ProcessLookupError()), open_port, None, False),
        ("살아있음+닫힘", kill_with(None), free_port(), None, False),
        ("살아있음+열림", kill_with(None), open_port, None, True),
    ]
    try:
        for name, kill, port, conn, alive in cases:
            info = {"pid": 4242, "port": port, "url": f"http://127.0.0.1:{port}/"}
            f.write_text(json.dumps(info))
            o.os.kill = kill
            o.socket.create_connection = conn or real_conn
            got = o.running()
            if alive:
                assert got == info, (name, got)
                assert f.exists(), f"{name}: server.json 이 지워지면 안 돼요"
            else:
                assert got is None, (name, got)
                assert not f.exists(), f"{name}: server.json 이 남으면 안 돼요"
            print("ok", name)
    finally:
        o.os.kill, o.socket.create_connection = real_kill, real_conn

    # 실제 다른 사용자 프로세스(PID 1, root)로 재현: 가짜 kill 없이 PermissionError 경로를 타요.
    if os.getuid() != 0:
        try:
            os.kill(1, 0); real_perm = False
        except PermissionError:
            real_perm = True
        if real_perm:
            f.write_text(json.dumps({"pid": 1, "port": free_port()}))
            assert o.running() is None and not f.exists(), "실제 PID 1 + 닫힌 포트"
            info = {"pid": 1, "port": open_port}
            f.write_text(json.dumps(info))
            assert o.running() == info and f.exists(), "실제 PID 1 + 열린 포트"
            print("ok 실제 PID 1(root) 닫힘·열림")
        else:
            print("skip 실제 PID 1: 권한 오류가 안 나는 환경")

    # 잘못된 실행 정보는 지우고 None
    for bad in ['{"pid": "1", "port": 1}', '{"pid": 1, "port": 70000}', "{깨짐"]:
        f.write_text(bad)
        assert o.running() is None and not f.exists(), bad
    assert o.running() is None   # 파일 없음
    print("ok 잘못된 정보·파일 없음")
    listener.close()
print("PASS running PID 재사용 회귀 시험")
