import pytest
from fastapi.testclient import TestClient

from app.agent import AgentDeps
from app.config import Settings
from app.llm import LLMRouter, MockProvider
from app.main import create_app
from app.models import Lead
from app.rag import HashEmbedder, load_kb_chunks
from app.repo import MemoryRepo

API_KEY = "test-key"


@pytest.fixture
def settings() -> Settings:
    return Settings(_env_file=None, llm_provider="mock", api_key=API_KEY, storage="memory",
                    demo_max_per_session=5, demo_max_per_day=50)


@pytest.fixture
def deps(settings) -> AgentDeps:
    repo = MemoryRepo()
    embedder = HashEmbedder()
    repo.replace_chunks(load_kb_chunks(embedder))
    return AgentDeps(repo=repo, router=LLMRouter(MockProvider()), embedder=embedder, settings=settings)


@pytest.fixture
def client(deps) -> TestClient:
    return TestClient(create_app(deps))


@pytest.fixture
def auth() -> dict:
    return {"X-API-Key": API_KEY}


@pytest.fixture
def wa_lead(deps) -> Lead:
    """A WhatsApp lead who already said YES."""
    return deps.repo.create_lead(Lead(phone="+919876543210", name="Asha", consent="yes", stage="engaged"))
