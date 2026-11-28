"""跨模块业务逻辑测试：验证至少两个模块间的完整数据流。
每条测试构建真实关联并断言业务结果。
"""
from __future__ import annotations

import pytest

from app.services import pipeline
from app.store import store


class TestCraftCategoryToArtisanChain:
    """测试1: 技艺分类 → 传承人 关联链"""

    def test_artisan_set_craft_category(self):
        result = pipeline.set_artisan_craft_category(artisan_id=1, craft_category_id=1)
        assert result["ok"] is True
        assert "已关联技艺门类" in result["message"]

        artisan = store.find("artisan", 1)
        assert artisan is not None
        assert artisan.get("门类ID") == 1
        assert artisan.get("所属门类") == store.find("craft_category", 1)["门类名称"]

    def test_artisan_ref_nonexistent_category(self):
        result = pipeline.set_artisan_craft_category(artisan_id=1, craft_category_id=999)
        assert result["ok"] is False
        assert "不存在" in result["message"]

    def test_artisan_ref_nonexistent_artisan(self):
        result = pipeline.set_artisan_craft_category(artisan_id=999, craft_category_id=1)
        assert result["ok"] is False


class TestArtisanToApprenticeChain:
    """测试2: 传承人 → 学徒 拜师链"""

    def test_apprentice_set_artisan(self):
        result = pipeline.set_apprentice_artisan(apprentice_id=1, artisan_id=2)
        assert result["ok"] is True
        assert "已拜师" in result["message"]

        apprentice = store.find("apprentice", 1)
        assert apprentice is not None
        assert apprentice.get("师傅ID") == 2
        assert apprentice.get("师傅姓名") == store.find("artisan", 2)["姓名"]

    def test_apprentice_ref_nonexistent(self):
        result = pipeline.set_apprentice_artisan(apprentice_id=999, artisan_id=1)
        assert result["ok"] is False


class TestCraftCategoryToSkillCardChain:
    """测试3: 技艺分类 → 技艺图谱 归门链"""

    def test_skill_card_set_category(self):
        result = pipeline.set_skill_card_category(skill_card_id=1, craft_category_id=2)
        assert result["ok"] is True
        assert "已归入门类" in result["message"]

        card = store.find("skill_card", 1)
        assert card.get("门类ID") == 2
        assert card.get("所属门类") == store.find("craft_category", 2)["门类名称"]


class TestSkillCardToRawMaterialChain:
    """测试4: 技艺图谱 → 原材料 原料服务链"""

    def test_raw_material_set_skill(self):
        result = pipeline.set_raw_material_skill(raw_material_id=2, skill_card_id=1)
        assert result["ok"] is True
        assert "已关联技艺" in result["message"]

        material = store.find("raw_material", 2)
        assert material.get("服务技艺ID") == 1
        assert material.get("服务技艺名称") == store.find("skill_card", 1)["技艺名称"]


class TestSkillCardToToolingChain:
    """测试5: 技艺图谱 → 工具器械 工具关联链"""

    def test_tooling_set_skill(self):
        result = pipeline.set_tooling_skill(tooling_id=2, skill_card_id=3)
        assert result["ok"] is True
        assert "已关联技艺" in result["message"]

        tool = store.find("tooling", 2)
        assert tool.get("关联技艺ID") == 3
        assert tool.get("关联技艺名称") == store.find("skill_card", 3)["技艺名称"]


class TestCreationWorkMultiRefChain:
    """测试6: 技艺图谱 + 传承人 → 作品创作 双重关联"""

    def test_creation_work_set_relations(self):
        result = pipeline.set_creation_work_relations(
            creation_work_id=2, skill_card_id=2, artisan_id=3
        )
        assert result["ok"] is True
        assert "已关联技艺" in result["message"]
        assert "传承人" in result["message"]

        work = store.find("creation_work", 2)
        assert work.get("技艺ID") == 2
        assert work.get("创作者ID") == 3
        assert work.get("技艺名称") == store.find("skill_card", 2)["技艺名称"]
        assert work.get("创作者姓名") == store.find("artisan", 3)["姓名"]


class TestAuthenticationWorkChain:
    """测试7: 作品 → 认证 作品认证链"""

    def test_authentication_set_work(self):
        result = pipeline.set_authentication_work(authentication_id=2, creation_work_id=1)
        assert result["ok"] is True
        assert "已关联作品" in result["message"]

        auth = store.find("authentication", 2)
        assert auth.get("作品ID") == 1
        assert auth.get("作品名称") == store.find("creation_work", 1)["作品名称"]


class TestTrainingPlanRelationsChain:
    """测试8: 传习所 + 传承人 → 培训方案 双关联"""

    def test_training_plan_set_relations(self):
        result = pipeline.set_training_plan_relations(
            training_plan_id=2, workshop_id=2, artisan_id=2
        )
        assert result["ok"] is True
        assert "已关联传习所与传承人" in result["message"]

        plan = store.find("training_plan", 2)
        assert plan.get("传习所ID") == 2
        assert plan.get("师傅ID") == 2
        assert plan.get("传习所名称") == store.find("workshop", 2)["场所名称"]


class TestFieldSurveyCategoryChain:
    """测试9: 技艺分类 → 田野调查 调查关联"""

    def test_field_survey_set_category(self):
        result = pipeline.set_field_survey_category(field_survey_id=2, craft_category_id=3)
        assert result["ok"] is True
        assert "已关联门类" in result["message"]

        survey = store.find("field_survey", 2)
        assert survey.get("技艺门类ID") == 3


class TestDigitizationSkillChain:
    """测试10: 技艺图谱 → 数字化采集 数字化关联"""

    def test_digitization_set_skill(self):
        result = pipeline.set_digitization_skill(digitization_id=2, skill_card_id=2)
        assert result["ok"] is True
        assert "已关联技艺" in result["message"]

        digi = store.find("digitization", 2)
        assert digi.get("技艺ID") == 2


class TestIpRightRelationsChain:
    """测试11: 作品+技艺 → 知识产权 权属关联"""

    def test_ip_right_set_relations(self):
        result = pipeline.set_ip_right_relations(
            ip_right_id=2, creation_work_id=2, skill_card_id=2
        )
        assert result["ok"] is True
        assert "已关联相应实体" in result["message"]

        ipr = store.find("ip_right", 2)
        assert ipr.get("作品ID") == 2
        assert ipr.get("技艺ID") == 2


class TestEvaluationRelationsChain:
    """测试12: 传承人+门类 → 传承评估 评估关联"""

    def test_evaluation_set_relations(self):
        result = pipeline.set_evaluation_relations(
            evaluation_id=2, artisan_id=2, craft_category_id=2
        )
        assert result["ok"] is True
        assert "已关联相应实体" in result["message"]

        ev = store.find("evaluation", 2)
        assert ev.get("传承人ID") == 2
        assert ev.get("门类ID") == 2


class TestEmerRescueCategoryChain:
    """测试13: 技艺分类 → 濒危抢救"""

    def test_emer_rescue_set_category(self):
        result = pipeline.set_emer_rescue_category(emer_rescue_id=2, craft_category_id=2)
        assert result["ok"] is True
        assert "已关联门类" in result["message"]

        rescue = store.find("emer_rescue", 2)
        assert rescue.get("门类ID") == 2


class TestHeritageChainTrace:
    """测试14: 传承链追溯 — 验证完整的多模块链路"""

    def test_heritage_chain_by_artisan(self):
        # 先用 bootstrap 确保引用关系完整
        bootstrap_result = pipeline.bootstrap_cross_references()
        assert bootstrap_result["ok"] is True

        # 从传承人出发追溯
        result = pipeline.heritage_chain(artisan_id=1)
        assert result.get("ok") is True
        chain = result.get("chain", {})

        nodes = chain.get("nodes", [])
        edges = chain.get("edges", [])

        # 应包含传承人、门类（如果有）、学徒、作品节点
        node_types = [n.get("type") for n in nodes]
        assert "artisan" in node_types, f"传承链应包含 artisan 节点，当前节点: {node_types}"

        # 应该有至少 2 条边（门类→传承人，传承人→学徒/作品等）
        assert len(edges) >= 1, f"传承链应包含至少1条边，当前边数: {len(edges)}"

    def test_heritage_chain_by_skill_card(self):
        result = pipeline.heritage_chain(skill_card_id=1)
        assert result.get("ok") is True
        chain = result.get("chain", {})
        nodes = chain.get("nodes", [])
        assert len(nodes) >= 1, "技艺追溯至少应包含技艺卡片节点"


class TestBootstrapCompleteness:
    """测试15: 引导建立所有跨模块引用后验证完整性"""

    def test_bootstrap_all_success(self):
        result = pipeline.bootstrap_cross_references()
        assert result["ok"] is True
        assert result["total"] > 20, f"bootstrap 应建立超过20条引用，实际 {result['total']}"
        assert result["success"] >= result["total"] - 1, "bootstrap 应几乎全部成功"

    def test_bootstrap_then_verify_refs(self):
        # Bootstrap 已在 test_heritage_chain_by_artisan 中调用，验证存量
        overview = pipeline.module_overview_with_refs()
        cross_links = overview.get("cross_links", {})

        # 每位传承人应有关联门类（种子数据有3条）
        assert cross_links.get("artisan_with_category", 0) >= 3

        # 每位学徒应有关联师傅
        assert cross_links.get("apprentice_with_artisan", 0) >= 3

        # 技艺图谱应归入门类
        assert cross_links.get("skill_card_with_category", 0) >= 3

        # 原材料应关联技艺
        assert cross_links.get("raw_material_with_skill", 0) >= 3

        # 工具应关联技艺
        assert cross_links.get("tooling_with_skill", 0) >= 3

        # 作品应有双重关联
        assert cross_links.get("creation_work_with_relations", 0) >= 3

        # 认证应关联作品
        assert cross_links.get("authentication_with_work", 0) >= 3


class TestExhibitionRelationsChain:
    """测试16: 展览关联作品和传承人"""

    def test_exhibition_set_relations(self):
        result = pipeline.set_exhibition_relations(
            exhibition_id=2, creation_work_ids=[1, 2], artisan_ids=[1, 3]
        )
        assert result["ok"] is True
        assert "已关联" in result["message"]

        exh = store.find("exhibition", 2)
        assert exh.get("展品ID列表") == [1, 2]
        assert exh.get("传承人ID列表") == [1, 3]
        assert len(exh.get("展品名称", [])) == 2

# ── 认证追溯：作品与证书、同名作品隔离、去重与回执 ─────────────────

import threading
import time

import app.services.pipeline as pipeline_module


def _reset_store() -> None:
    """每个场景前恢复干净的种子数据与引用关系，避免用例互相污染。"""
    from app.seed import SEED_ROWS

    from app.store import store

    with store.lock:
        store._tables = {
            name: [dict(row) for row in rows] for name, rows in SEED_ROWS.items()
        }
        store._receipts = {}
        store._receipt_seq = 0
    pipeline.bootstrap_cross_references()


def _add_work(work_id: int, name: str, skill_card_id: int, artisan_id: int) -> None:
    from app.store import store

    with store.lock:
        store.rows("creation_work").append({
            "id": work_id, "status": "已确认", "pending": False, "abnormal": False,
            "作品名称": name, "所用技艺": "雕刻", "创作周期": "一年",
            "尺寸规格": "30cm", "登记编号": f"CREA-{work_id:04d}",
            "技艺ID": skill_card_id, "技艺名称": store.find("skill_card", skill_card_id)["技艺名称"],
            "创作者ID": artisan_id, "创作者姓名": store.find("artisan", artisan_id)["姓名"],
        })


def _add_auth(auth_id: int, work_id: int, cert_no: str) -> None:
    from app.store import store

    with store.lock:
        store.rows("authentication").append({
            "id": auth_id, "status": "已确认", "pending": False, "abnormal": False,
            "认证类型": "作品认证", "评审专家": "专家组", "认证日期": "2026-09-01",
            "有效期限": "2027-09-01", "登记编号": cert_no,
            "作品ID": work_id, "作品名称": store.find("creation_work", work_id)["作品名称"],
        })


def _node_types(chain: dict) -> list[str]:
    return [n["type"] for n in chain["nodes"]]


class TestHeritageChainIncludesWorksAndCertificates:
    """测试17: 已有作品认证关系时，追溯链必须带到作品与证书。"""

    def setup_method(self):
        _reset_store()

    def test_chain_by_skill_contains_work_and_certificate(self):
        result = pipeline.heritage_chain(skill_card_id=1)
        chain = result["chain"]
        types = _node_types(chain)
        assert "creation_work" in types
        assert "authentication" in types

        cert = chain["certificate_index"][0]
        assert cert["certificate_id"] == "AUTH-0001"
        assert cert["authentication_id"] == 1
        assert cert["work_id"] == 1

    def test_chain_by_artisan_contains_work_and_certificate(self):
        chain = pipeline.heritage_chain(artisan_id=1)["chain"]
        types = _node_types(chain)
        assert "creation_work" in types
        assert "authentication" in types
        assert chain["certificate_index"][0]["work_id"] == 1

    def test_receipt_exposes_work_and_certificate_numbers(self):
        issued = pipeline.issue_heritage_receipt(skill_card_id=1, process_step="雕刻面层")
        assert issued["ok"] is True
        receipt = issued["receipt"]
        certs = receipt["certificates"]
        assert len(certs) == 1
        assert certs[0]["certificate_no"] == "AUTH-0001"
        assert certs[0]["work_id"] == 1
        assert receipt["process_step"] == "雕刻面层"

        looked_up = pipeline.get_heritage_receipt(receipt["receipt_id"])
        assert looked_up["receipt"]["certificates"][0]["work_id"] == 1


class TestSameNameWorksDoNotCrossLink:
    """测试18: 两件同名作品各自绑定的证书不能串到对方链上。"""

    def setup_method(self):
        _reset_store()

    def test_same_name_works_keep_their_own_certificates(self):
        # 1 号技艺、1 号传承人通向 1 号雕刻；另建一件同名 2 号雕刻，归属 2 号技艺/传承人。
        _add_work(10, "同名雕刻", 1, 1)
        _add_auth(10, 10, "AUTH-0010")
        _add_work(20, "同名雕刻", 2, 2)
        _add_auth(20, 20, "AUTH-0020")

        chain1 = pipeline.heritage_chain(skill_card_id=1, artisan_id=1)["chain"]
        work_ids_1 = {n["id"] for n in chain1["nodes"] if n["type"] == "creation_work"}
        cert_works_1 = {c["work_id"] for c in chain1["certificate_index"]}
        # 链 1 只应包含属于 1 号技艺/1 号传承人的作品（1 和 10）。
        assert work_ids_1 == {1, 10}
        assert cert_works_1 == {1, 10}
        assert 20 not in cert_works_1

        chain2 = pipeline.heritage_chain(skill_card_id=2, artisan_id=2)["chain"]
        work_ids_2 = {n["id"] for n in chain2["nodes"] if n["type"] == "creation_work"}
        cert_works_2 = {c["work_id"] for c in chain2["certificate_index"]}
        assert work_ids_2 == {2, 20}
        assert cert_works_2 == {2, 20}
        assert 10 not in cert_works_2

    def test_certificate_links_by_reference_not_by_name(self):
        # 两件同名作品，只有 1 号作品有证书；2 号作品不得因同名而继承该证书。
        _add_work(10, "同名雕刻", 1, 1)
        _add_work(20, "同名雕刻", 1, 1)  # 同一技艺和传承人下另有一件同名作品
        _add_auth(10, 10, "AUTH-0010")

        chain = pipeline.heritage_chain(skill_card_id=1)["chain"]
        cert = next(c for c in chain["certificate_index"] if c["authentication_id"] == 10)
        assert cert["work_id"] == 10  # 指向实际绑定的 1 号作品主键，而不是同名的 2 号
        assert cert["work_name"] == "同名雕刻"

        # 只有 1 号证书，不能凭空给同名作品生成第二份证书节点。
        auth_nodes = [n for n in chain["nodes"] if n["type"] == "authentication"]
        assert {n["id"] for n in auth_nodes} == {1, 10}


class TestCertificateDeduplicationWithSeparatePaths:
    """测试19: 同时按技艺和传承人追溯时，证书节点只出现一次，路径可分别核对。"""

    def setup_method(self):
        _reset_store()

    def test_shared_certificate_node_appears_once(self):
        # 1 号技艺 + 1 号传承人同时命中同一件作品和同一份证书。
        chain = pipeline.heritage_chain(skill_card_id=1, artisan_id=1)["chain"]
        auth_nodes = [n for n in chain["nodes"] if n["type"] == "authentication"]
        ids = [n["id"] for n in auth_nodes]
        assert ids.count(1) == 1, f"证书节点应只出现一次，实际 {ids}"

        cert = next(c for c in chain["certificate_index"] if c["authentication_id"] == 1)
        origins = {p["origin"] for p in cert["paths"]}
        assert origins == {"skill_card_1", "artisan_1"}
        skill_path = next(p["path"] for p in cert["paths"] if p["origin"] == "skill_card_1")
        artisan_path = next(p["path"] for p in cert["paths"] if p["origin"] == "artisan_1")
        assert skill_path == ["skill_card_1", "creation_work_1", "authentication_1"]
        assert artisan_path == ["artisan_1", "creation_work_1", "authentication_1"]

    def test_each_origin_path_is_verifiable(self):
        chain = pipeline.heritage_chain(skill_card_id=1, artisan_id=1)["chain"]
        skill_paths = chain["origin_paths"]["skill_card_1"]
        artisan_paths = chain["origin_paths"]["artisan_1"]
        assert ["skill_card_1", "creation_work_1", "authentication_1"] in skill_paths
        assert ["artisan_1", "creation_work_1", "authentication_1"] in artisan_paths


class TestReceiptFrozenAgainstRebinding:
    """测试20: 已提交佐证的旧回执，在后续合法改绑后不指向另一件作品。"""

    def setup_method(self):
        _reset_store()

    def test_rebinding_does_not_rewrite_issued_receipt(self):
        # 认证 2 一开始绑定作品 1；签发回执后再合法改绑到另一件同名作品 2。
        pipeline.set_authentication_work(authentication_id=2, creation_work_id=1)
        issued = pipeline.issue_heritage_receipt(
            skill_card_id=1, process_step="阴刻工序", operator="保护专员甲")
        receipt_id = issued["receipt"]["receipt_id"]
        frozen_work = next(c for c in issued["receipt"]["certificates"]
                           if c["authentication_id"] == 2)["work_id"]
        assert frozen_work == 1

        # 认证员把同一份证书重新关联到 2 号作品（同名实物）。
        rebind = pipeline.set_authentication_work(authentication_id=2, creation_work_id=2)
        assert rebind["ok"] is True

        looked_up = pipeline.get_heritage_receipt(receipt_id)["receipt"]
        after = next(c for c in looked_up["certificates"] if c["authentication_id"] == 2)
        assert after["work_id"] == 1, "旧回执不得因改绑改指向 2 号作品"

        verified = pipeline.verify_heritage_receipt(receipt_id)
        check = next(c for c in verified["certificates"] if c["authentication_id"] == 2)
        assert check["work_id"] == 1          # 回执仍指向签发时作品
        assert check["current_work_id"] == 2  # 当前证书已改绑
        assert check["still_bound"] is False  # 明确提示改绑，便于对照

    def test_receipt_reflects_new_chain_only_when_explicitly_issued(self):
        issued_old = pipeline.issue_heritage_receipt(skill_card_id=1)["receipt"]
        # 认证 1 合法改绑到同一技艺下的另一件作品 10：两张回执各自的冻结对象应不同。
        _add_work(10, "同名雕刻", 1, 1)
        pipeline.set_authentication_work(authentication_id=1, creation_work_id=10)
        issued_new = pipeline.issue_heritage_receipt(skill_card_id=1, process_step="复核")["receipt"]

        old_cert = next(c for c in issued_old["certificates"] if c["authentication_id"] == 1)
        new_cert = next(c for c in issued_new["certificates"] if c["authentication_id"] == 1)
        assert old_cert["work_id"] == 1
        assert new_cert["work_id"] == 10
        assert old_cert["certificate_no"] == new_cert["certificate_no"] == "AUTH-0001"


class TestConcurrentRebindAndTrace:
    """测试21: 认证改绑与追溯读取交错时，读取拿到的是完整快照，不会串到同名作品。"""

    def setup_method(self):
        _reset_store()

    def test_concurrent_trace_never_observes_torn_state(self):
        _add_work(10, "同名雕刻", 1, 1)
        _add_auth(10, 10, "AUTH-0010")
        _add_work(20, "同名雕刻", 1, 1)
        _add_auth(20, 20, "AUTH-0020")

        errors: list[str] = []
        stop = threading.Event()

        def reader():
            while not stop.is_set():
                chain = pipeline.heritage_chain(skill_card_id=1, artisan_id=1)["chain"]
                by_auth = {n["id"]: n for n in chain["nodes"] if n["type"] == "authentication"}
                # 每份证书必须自洽：证书节点上的作品号必须能在本链作品中找到。
                work_ids = {n["id"] for n in chain["nodes"] if n["type"] == "creation_work"}
                for auth_id, node in by_auth.items():
                    wid = node["data"].get("作品ID")
                    if str(wid) not in {str(x) for x in work_ids}:
                        errors.append(f"证书 {auth_id} 指向链外作品 {wid}")

        def writer():
            for i in range(400):
                target = 10 if i % 2 == 0 else 20
                pipeline.set_authentication_work(authentication_id=10, creation_work_id=target)

        threads = [threading.Thread(target=reader) for _ in range(3)]
        for t in threads:
            t.start()
        writer_thread = threading.Thread(target=writer)
        writer_thread.start()
        writer_thread.join()
        stop.set()
        for t in threads:
            t.join()
        assert not errors, errors[:5]


class TestCombinedOriginReceipt:
    """测试22: 联合追溯签发的回执同时冻结两条来源路径，且证书只列一次。"""

    def setup_method(self):
        _reset_store()

    def test_combined_receipt_keeps_single_cert_with_two_paths(self):
        issued = pipeline.issue_heritage_receipt(
            skill_card_id=1, artisan_id=1, process_step="打磨")["receipt"]
        certs = [c for c in issued["certificates"] if c["authentication_id"] == 1]
        assert len(certs) == 1
        origins = {p["origin"] for p in certs[0]["paths"]}
        assert origins == {"skill_card_1", "artisan_1"}
        assert issued["origins"] == ["skill_card_1", "artisan_1"]

    def test_combined_receipt_isolated_from_other_same_name_work(self):
        _add_work(20, "同名雕刻", 1, 1)
        _add_auth(20, 20, "AUTH-0020")
        receipt = pipeline.issue_heritage_receipt(skill_card_id=1, artisan_id=1)["receipt"]
        by_auth = {c["authentication_id"]: c for c in receipt["certificates"]}
        assert by_auth[20]["work_id"] == 20
        # 大范围改绑 20 号证书后，旧回执仍指向 20 号作品本身。
        pipeline.set_authentication_work(authentication_id=20, creation_work_id=1)
        again = pipeline.get_heritage_receipt(receipt["receipt_id"])["receipt"]
        assert {c["authentication_id"]: c["work_id"] for c in again["certificates"]}[20] == 20
