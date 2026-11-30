import re
from pathlib import Path
from threading import RLock

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.config.settings import settings


class KnowledgeService:
    """Load, split and retrieve local PCB knowledge documents."""

    supported_suffixes = {".md", ".txt", ".pdf"}

    def __init__(self, directory: Path | None = None):
        self.directory = directory or settings.knowledge_path
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=120,
            separators=["\n\n", "\n", "。", "！", "？", ".", "!", "?", " "],
        )
        self._signature: tuple | None = None
        self._chunks: list[Document] = []
        self._vector_store: InMemoryVectorStore | None = None
        self._lock = RLock()

    def _files(self) -> list[Path]:
        if not self.directory.exists():
            return []
        return sorted(
            path
            for path in self.directory.rglob("*")
            if path.is_file() and path.suffix.lower() in self.supported_suffixes
        )

    @staticmethod
    def _file_signature(files: list[Path]) -> tuple:
        return tuple((str(path), path.stat().st_mtime_ns, path.stat().st_size) for path in files)

    def _load(self, path: Path) -> list[Document]:
        if path.suffix.lower() == ".pdf":
            reader = PdfReader(str(path))
            return [
                Document(page_content=text, metadata={"page": page_number})
                for page_number, page in enumerate(reader.pages)
                if (text := (page.extract_text() or "").strip())
            ]
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".md":
            sections = [
                section.strip()
                for section in re.split(r"(?=^#{1,3}\s+)", text, flags=re.MULTILINE)
                if section.strip()
            ]
            return [
                Document(
                    page_content=section,
                    metadata={"section": section.splitlines()[0].lstrip("# ")},
                )
                for section in sections
            ]
        return [Document(page_content=text)]

    def _ensure_index(self) -> None:
        files = self._files()
        signature = self._file_signature(files)
        if signature == self._signature:
            return
        with self._lock:
            if signature == self._signature:
                return
            documents: list[Document] = []
            for path in files:
                for document in self._load(path):
                    document.metadata["source"] = str(path)
                    documents.append(document)
            self._chunks = self.splitter.split_documents(documents) if documents else []
            self._vector_store = None
            if (
                self._chunks
                and settings.openai_api_key
                and settings.knowledge_use_embeddings
            ):
                try:
                    embeddings = OpenAIEmbeddings(
                        model=settings.openai_embedding_model,
                        api_key=settings.openai_api_key,
                        base_url=settings.openai_base_url,
                    )
                    store = InMemoryVectorStore(embeddings)
                    store.add_documents(self._chunks)
                    self._vector_store = store
                except Exception:
                    self._vector_store = None
            self._signature = signature

    @staticmethod
    def _tokens(text: str) -> set[str]:
        normalized = text.lower()
        tokens = set(re.findall(r"[a-z0-9_]+", normalized))
        for sequence in re.findall(r"[\u4e00-\u9fff]+", normalized):
            if len(sequence) == 1:
                tokens.add(sequence)
                continue
            for size in (2, 3, 4):
                tokens.update(
                    sequence[index : index + size]
                    for index in range(max(len(sequence) - size + 1, 0))
                )
        aliases = {
            "开路": {"open", "open_circuit"},
            "短路": {"short", "short_circuit"},
            "缺孔": {"missing_hole", "pin_hole"},
            "鼠咬": {"mouse_bite", "mousebite"},
            "毛刺": {"spur"},
            "多余铜": {"spurious_copper", "copper"},
        }
        for term, equivalents in aliases.items():
            if term in normalized or equivalents.intersection(tokens):
                tokens.add(term)
                tokens.update(equivalents)
        return tokens

    def _lexical_search(self, query: str, k: int) -> list[tuple[Document, float]]:
        query_tokens = self._tokens(query)
        defect_terms = {
            "缺孔": {"missing_hole", "pin_hole"},
            "鼠咬": {"mouse_bite", "mousebite"},
            "开路": {"open", "open_circuit"},
            "短路": {"short", "short_circuit"},
            "毛刺": {"spur"},
            "多余铜": {"spurious_copper", "copper"},
        }
        requested_defects = {
            term
            for term, aliases in defect_terms.items()
            if term in query or aliases.intersection(query_tokens)
        }
        ranked = []
        for chunk in self._chunks:
            chunk_tokens = self._tokens(chunk.page_content)
            overlap = len(query_tokens & chunk_tokens)
            phrase_bonus = 2 if query.lower() in chunk.page_content.lower() else 0
            defect_bonus = 4 * sum(
                term in chunk.page_content for term in requested_defects
            )
            heading = str(chunk.metadata.get("section", ""))
            heading_bonus = 4 * sum(term in heading for term in requested_defects)
            score = (
                overlap + phrase_bonus + defect_bonus + heading_bonus
            ) / max(len(query_tokens), 1)
            if score > 0:
                ranked.append((chunk, score))
        ranked.sort(key=lambda item: item[1], reverse=True)
        return ranked[:k]

    def search(self, query: str, k: int | None = None) -> list[dict]:
        self._ensure_index()
        limit = max(1, min(k or settings.knowledge_top_k, 10))
        retrieval = "lexical"
        if self._vector_store is not None:
            try:
                matches = self._vector_store.similarity_search_with_score(query, k=limit)
                retrieval = "embedding"
            except Exception:
                matches = self._lexical_search(query, limit)
        else:
            matches = self._lexical_search(query, limit)
        return [
            {
                "content": document.page_content,
                "source": Path(str(document.metadata.get("source", "unknown"))).name,
                "page": document.metadata.get("page"),
                "score": round(float(score), 6),
                "retrieval": retrieval,
            }
            for document, score in matches
        ]


knowledge_service = KnowledgeService()
