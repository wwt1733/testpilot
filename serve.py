"""A single local runner. No user URLs, scripts, credentials or billable calls."""

import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import CASES, ROOT, browser_for, run_case, sync_playwright
from ledger import explain
from planner import rules

app = FastAPI(title="TestPilot")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)
gate = Lock()


class Job(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: str = Field(min_length=2, max_length=150)
    variant: int = Field(ge=0, le=2)
    fault: str = Field(max_length=16)


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/sample/recording.js")
def recording():
    return FileResponse(ROOT / "sample/recording.js", media_type="text/javascript")


@app.get("/sample/frames/{name}")
def frame(name: str):
    if not name.endswith(".jpg") or not name[:-4].replace("-", "").isalnum():
        raise HTTPException(404)
    path = ROOT / "sample/frames" / name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


@app.post("/run")
def run(job: Job, x_local_demo: str = Header(default="")):
    if x_local_demo != "testpilot":
        raise HTTPException(403, "请从本地演示页启动。")
    try:
        goal = rules(job.task)
    except ValueError as err:
        raise HTTPException(422, str(err)) from None
    if job.fault not in CASES[goal]:
        raise HTTPException(422, "该故障与任务不匹配，请调整场景。")
    if not gate.acquire(blocking=False):
        raise HTTPException(409, "浏览器正在执行上一条任务。")
    try:
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            b = browser_for(pw)
            try:
                case = run_case(b, job.task, job.variant, job.fault, Path(tmp))
            finally:
                b.close()
            images = {
                p.name: "data:image/jpeg;base64,"
                + base64.b64encode(p.read_bytes()).decode("ascii")
                for p in Path(tmp).glob("*.jpg")
            }
            return dict(case=dict(case, diagnosis=explain(case)), images=images)
    finally:
        gate.release()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8766, access_log=False)
