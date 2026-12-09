from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.kubernetes.routes import router as kubernetes_router
from app.troubleshooting.routes import router as troubleshooting_router

app = FastAPI(
    title="KubeOps Intelligence",
    description="Kubernetes Production Operations & Intelligent Troubleshooting Platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(kubernetes_router)
app.include_router(troubleshooting_router)


@app.get("/")
def root():
    return {
        "project": "KubeOps Intelligence",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }
