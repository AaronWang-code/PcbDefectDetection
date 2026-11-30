from app.services.knowledge import KnowledgeService


def test_knowledge_service_loads_splits_and_retrieves_markdown(tmp_path):
    (tmp_path / "pcb.md").write_text(
        "# PCB 缺陷\n\n短路通常由残铜或蚀刻不足造成，应进行电气复测。\n\n"
        "开路表示导线不连续，可能来自划伤或蚀刻过度。",
        encoding="utf-8",
    )
    service = KnowledgeService(tmp_path)

    results = service.search("PCB 短路的原因是什么", k=2)

    assert results
    assert "短路" in results[0]["content"]
    assert results[0]["source"] == "pcb.md"
    assert results[0]["retrieval"] == "lexical"


def test_chinese_defect_terms_expand_to_model_aliases():
    tokens = KnowledgeService._tokens("PCB 开路缺陷的原因和复核方法")

    assert "开路" in tokens
    assert "open_circuit" in tokens
    assert "复核" in tokens
