"""跨模块业务流水线：技艺传承链追溯、作品认证链、模块关联查询和写入。
所有操作基于内存 store，无外部依赖。
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from functools import wraps
from typing import Any

from app.store import store


# ── 单模块引用字段读取 ──────────────────────────────────────────

def _ref_field(module: str, entry_id: int, field: str) -> Any | None:
    """读取某个模块中某条记录的指定字段值（用于跨模块引用查找）。"""
    entry = store.find(module, entry_id)
    if entry is None:
        return None
    return entry.get(field)


def _find_by_field(module: str, field: str, value: Any) -> dict[str, Any] | None:
    """在某个模块中按字段值查找第一条匹配记录。"""
    for row in store.rows(module):
        if str(row.get(field, "")) == str(value):
            return row
    return None


def _all_by_field(module: str, field: str, value: Any) -> list[dict[str, Any]]:
    """在某个模块中按字段值查找所有匹配记录。"""
    return [row for row in store.rows(module) if str(row.get(field, "")) == str(value)]


# ── 跨模块引用字段写入 ──────────────────────────────────────────

def _set_ref(module: str, entry_id: int, field: str, value: Any) -> bool:
    """为某个模块的某条记录设置引用字段。"""
    with store.lock:
        entry = store.find(module, entry_id)
        if entry is None:
            return False
        entry[field] = value
        return True


# ── 追溯链只读快照 ───────────────────────────────────────────────

# 作品与认证之间的关联只认引用字段，不认名称：两件同名作品各自绑定的证书
# 绝不能因为作品名称相同而被串到同一条传承链上。
def _work_ids_for_skill(works: list[dict[str, Any]], skill_card_id: int) -> list[dict[str, Any]]:
    return [w for w in works if str(w.get("技艺ID", "")) == str(skill_card_id)]


def _work_ids_for_artisan(works: list[dict[str, Any]], artisan_id: int) -> list[dict[str, Any]]:
    return [w for w in works if str(w.get("创作者ID", "")) == str(artisan_id)]


def _auths_for_work(auths: list[dict[str, Any]], work_id: Any) -> list[dict[str, Any]]:
    return [a for a in auths if str(a.get("作品ID", "")) == str(work_id)]


def _node_key(node_type: str, node_id: Any) -> str:
    return f"{node_type}_{node_id}"


def _work_name(work_id: Any) -> str:
    """按作品主键取当前作品名。名称只用于展示，任何关联判断都只认主键。"""
    if work_id is None:
        return ""
    work = store.find("creation_work", int(work_id))
    return work.get("作品名称", "") if work else ""


def _work_no(work_id: Any) -> str:
    """按作品主键取登记编号（作品号），同样只用于展示与回执留档。"""
    if work_id is None:
        return ""
    work = store.find("creation_work", int(work_id))
    return work.get("登记编号", "") if work else ""


class _ChainBuilder:
    """在单次追溯内收集节点与边。

    - 节点按 (类型, 主键) 去重：同一份证书即便被技艺链和传承人链同时遇到，也只出现一次。
    - 边保留完整起点到终点的路径（``paths`` 为 ``{origin, path}`` 列表），因此合并去重后
      仍能分别核对从每个起点到证书的实际路径。
    """

    def __init__(self) -> None:
        self.nodes: list[dict[str, Any]] = []
        self.edges: list[dict[str, Any]] = []
        self._node_index: dict[str, dict[str, Any]] = {}
        self._edge_index: dict[tuple[str, str, str], dict[str, Any]] = {}

    def add_node(self, node_type: str, entry: dict[str, Any], origin: str) -> str:
        key = _node_key(node_type, entry["id"])
        existing = self._node_index.get(key)
        if existing is None:
            node = {
                "key": key,
                "type": node_type,
                "id": entry["id"],
                "label": entry.get(_label_field(node_type), ""),
                "data": copy.deepcopy(entry),
                "origins": [origin],
            }
            self.nodes.append(node)
            self._node_index[key] = node
        elif origin not in existing["origins"]:
            existing["origins"].append(origin)
        return key

    def add_edge(self, source: str, target: str, label: str, origin: str,
                 path: list[str]) -> None:
        dedupe_key = (source, target, label)
        edge = self._edge_index.get(dedupe_key)
        if edge is None:
            edge = {
                "from": source,
                "to": target,
                "label": label,
                "origins": [],
                "paths": [],
            }
            self._edge_index[dedupe_key] = edge
            self.edges.append(edge)
        if origin not in edge["origins"]:
            edge["origins"].append(origin)
        # paths 与 origins 成对记录，避免两条平行列表在合并时错位。
        if not any(p["origin"] == origin and p["path"] == path for p in edge["paths"]):
            edge["paths"].append({"origin": origin, "path": path})

    def link(self, source: str, target: str, label: str, origin: str,
             path: list[str], node_type: str, entry: dict[str, Any]) -> str:
        """确保目标节点存在并补一条从 source 到 target 的边。"""
        target_key = self.add_node(node_type, entry, origin)
        self.add_edge(source, target_key, label, origin, [*path, target_key])
        return target_key

    def paths_to(self, node_key: str) -> list[dict[str, Any]]:
        """返回所有以该节点为终点的路径（按起点分组，同一路径只保留一次）。"""
        paths: list[dict[str, Any]] = []
        for edge in self.edges:
            if edge["to"] != node_key:
                continue
            for item in edge["paths"]:
                if item not in paths:
                    paths.append(item)
        return paths


_LABEL_FIELDS = {
    "craft_category": "门类名称",
    "artisan": "姓名",
    "apprentice": "学徒姓名",
    "skill_card": "技艺名称",
    "creation_work": "作品名称",
    "authentication": "认证类型",
}


def _label_field(node_type: str) -> str:
    return _LABEL_FIELDS.get(node_type, "登记编号")


def _trace_from_skill(builder: _ChainBuilder, skill_card_id: int,
                      works: list[dict[str, Any]], auths: list[dict[str, Any]]) -> str:
    """从技艺图片出发：门类 ← 技艺 → 作品 → 证书。返回技艺节点键。"""
    card = store.find("skill_card", skill_card_id)
    assert card is not None
    origin = f"skill_card_{card['id']}"
    skill_key = builder.add_node("skill_card", card, origin)

    category_id = card.get("门类ID")
    if category_id:
        category = store.find("craft_category", int(category_id))
        if category:
            builder.link(skill_key, _node_key("craft_category", category["id"]),
                         "归入门类", origin, [skill_key], "craft_category", category)

    for work in _work_ids_for_skill(works, skill_card_id):
        work_key = builder.link(skill_key, _node_key("creation_work", work["id"]),
                                "创作作品", origin, [skill_key], "creation_work", work)
        for auth in _auths_for_work(auths, work["id"]):
            builder.link(work_key, _node_key("authentication", auth["id"]),
                         "认证", origin, [skill_key, work_key], "authentication", auth)
    return skill_key


def _trace_from_artisan(builder: _ChainBuilder, artisan_id: int,
                        works: list[dict[str, Any]], auths: list[dict[str, Any]]) -> str:
    """从传承人出发：门类 ← 传承人 → 学徒 / 作品 → 证书。返回传承人节点键。"""
    artisan = store.find("artisan", artisan_id)
    assert artisan is not None
    origin = f"artisan_{artisan['id']}"
    artisan_key = builder.add_node("artisan", artisan, origin)

    category_id = artisan.get("门类ID")
    if category_id:
        category = store.find("craft_category", int(category_id))
        if category:
            builder.link(artisan_key, _node_key("craft_category", category["id"]),
                         "所属门类", origin, [artisan_key], "craft_category", category)

    for app in [row for row in store.rows("apprentice")
                if str(row.get("师傅ID", "")) == str(artisan_id)]:
        builder.link(artisan_key, _node_key("apprentice", app["id"]),
                     "收徒", origin, [artisan_key], "apprentice", app)

    for work in _work_ids_for_artisan(works, artisan_id):
        work_key = builder.link(artisan_key, _node_key("creation_work", work["id"]),
                                "创作", origin, [artisan_key], "creation_work", work)
        for auth in _auths_for_work(auths, work["id"]):
            builder.link(work_key, _node_key("authentication", auth["id"]),
                         "认证", origin, [artisan_key, work_key], "authentication", auth)
    return artisan_key


def heritage_chain(skill_card_id: int | None = None, artisan_id: int | None = None) -> dict[str, Any]:
    """技艺传承链追溯：从技艺或传承人出发，追溯完整的传承链路。

    返回：技艺门类 → 技艺/传承人 → 学徒/作品 → 认证证书 的完整链路。
    - 作品与证书按引用字段（技艺ID / 创作者ID / 作品ID）连接，不按名称匹配；
      两件同名作品分别绑定的证书不会串到对方链上。
    - 节点按 (类型, 主键) 去重：同时按技艺与传承人追溯且命中同一份证书时，证书节点只出现一次。
    - 每条边都带 ``paths``：从各起点到该边的完整节点路径，去重后仍可分别核对。
    - 整段读取在 store 锁内完成，与认证改绑串行，读者得到的是改绑前或改绑后的完整快照。
    """
    with store.lock:
        # 先校验起点，起点不存在的报错与以前保持一致。
        if skill_card_id:
            if store.find("skill_card", skill_card_id) is None:
                return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
        if artisan_id:
            if store.find("artisan", artisan_id) is None:
                return {"ok": False, "message": f"传承人 {artisan_id} 不存在"}
        if not skill_card_id and not artisan_id:
            return {"ok": False, "message": "需要指定技艺卡片或传承人作为追溯起点"}

        works = store.rows("creation_work")
        auths = store.rows("authentication")

        builder = _ChainBuilder()
        origins: list[str] = []
        if skill_card_id:
            origins.append(_trace_from_skill(builder, skill_card_id, works, auths))
        if artisan_id:
            origins.append(_trace_from_artisan(builder, artisan_id, works, auths))

        chain = {
            "nodes": builder.nodes,
            "edges": builder.edges,
            "origins": origins,
            # 证书单独列出，方便保护专员从任一入口直接核对作品号与证书号。
            "certificate_index": [
                {
                    "node": node["key"],
                    "certificate_id": node["data"].get("登记编号", ""),
                    "authentication_id": node["id"],
                    "work_id": node["data"].get("作品ID"),
                    "work_no": _work_no(node["data"].get("作品ID")),
                    "work_name": _work_name(node["data"].get("作品ID")),
                    "auth_status": node["data"].get("status", ""),
                    "paths": builder.paths_to(node["key"]),
                }
                for node in builder.nodes
                if node["type"] == "authentication"
            ],
            # 实际作品关系：每件作品及其证书号，作品号既是主键也带登记编号。
            "work_index": [
                {
                    "node": node["key"],
                    "work_id": node["id"],
                    "work_no": node["data"].get("登记编号", ""),
                    "work_name": node["data"].get("作品名称", ""),
                    "certificate_ids": [
                        cert["data"].get("登记编号", "")
                        for cert in builder.nodes
                        if cert["type"] == "authentication"
                        and str(cert["data"].get("作品ID")) == str(node["id"])
                    ],
                }
                for node in builder.nodes
                if node["type"] == "creation_work"
            ],
            "origin_paths": {
                origin: _subtree_paths(builder, origin) for origin in origins
            },
        }
        return {"ok": True, "chain": chain}


def _subtree_paths(builder: _ChainBuilder, origin: str) -> list[list[str]]:
    """从某个起点到每个可达节点的完整路径，用于按入口分别核对。"""
    outgoing: dict[str, list[str]] = {}
    for edge in builder.edges:
        for item in edge["paths"]:
            if item["origin"] == origin:
                outgoing.setdefault(edge["from"], []).append(edge["to"])
    paths: list[list[str]] = []
    stack: list[tuple[str, list[str]]] = [(origin, [origin])]
    while stack:
        current, path = stack.pop()
        children = outgoing.get(current, [])
        if not children:
            paths.append(path)
        for child in children:
            if child in path:  # 防御环
                continue
            stack.append((child, [*path, child]))
    return paths


# ── 技艺证书追溯回执 ─────────────────────────────────────────────

def issue_heritage_receipt(
    *,
    skill_card_id: int | None = None,
    artisan_id: int | None = None,
    process_step: str = "",
    operator: str = "",
) -> dict[str, Any]:
    """为某条传承链签发“技艺证书追溯回执”。

    回执在签发这一刻冻结每份证书的证书号与作品号（以及当时的完整路径），
    签发之后无论认证记录被合法改绑到哪件作品，回执回查到的仍是签发时的对象，
    不会跟着改绑指向另一件作品。
    """
    # 追溯与签发放在同一把锁里完成，保证回执冻结的正是某一次完整读取到的链路：
    # 不会出现“读到一半时认证恰好在改绑”而把作品号和证书号拼错的情况。
    with store.lock:
        result = heritage_chain(skill_card_id=skill_card_id, artisan_id=artisan_id)
        if not result.get("ok"):
            return result
        chain = result["chain"]

        certificates = []
        for item in chain["certificate_index"]:
            certificates.append({
                "authentication_id": item["authentication_id"],
                "certificate_no": item["certificate_id"],
                "work_id": item["work_id"],
                "work_no": item["work_no"],
                "work_name": item["work_name"],
                "auth_status": item["auth_status"],
                "paths": copy.deepcopy(item["paths"]),
            })

        receipt = store.add_receipt({
            "issued_at": datetime.now(timezone.utc).isoformat(),
            "skill_card_id": skill_card_id,
            "artisan_id": artisan_id,
            "process_step": process_step,
            "operator": operator,
            "origins": list(chain["origins"]),
            "certificates": certificates,
            "chain": copy.deepcopy(chain),
        })
    return {"ok": True, "message": "技艺证书追溯回执已签发", "receipt": receipt}


def get_heritage_receipt(receipt_id: str) -> dict[str, Any]:
    """按回执号回查签发时冻结的作品号与证书号。"""
    receipt = store.get_receipt(receipt_id)
    if receipt is None:
        return {"ok": False, "message": f"追溯回执 {receipt_id} 不存在"}
    return {"ok": True, "receipt": receipt}


def verify_heritage_receipt(receipt_id: str) -> dict[str, Any]:
    """回查回执，并标注每份证书当前是否仍绑定在同一件作品上。

    回执本身始终指向签发时的作品号；``still_bound`` 只是提示认证记录此后是否改绑，
    供评审对照“回执所指编号”与“当前可用证书”，绝不改写回执。
    """
    stored = store.get_receipt(receipt_id)
    if stored is None:
        return {"ok": False, "message": f"追溯回执 {receipt_id} 不存在"}
    checks = []
    with store.lock:
        for item in stored["certificates"]:
            auth = store.find("authentication", int(item["authentication_id"]))
            current_work_id = auth.get("作品ID") if auth else None
            checks.append({
                **item,
                "current_work_id": current_work_id,
                "still_bound": str(current_work_id) == str(item["work_id"]),
            })
    return {"ok": True, "receipt_id": receipt_id, "certificates": checks}


# ── 跨模块业务操作 ───────────────────────────────────────────────

def _locked_write(fn):
    """写操作装饰器：与追溯读共享同一把 store 锁，避免读到改到一半的引用。

    返回给调用方的记录一律是深拷贝，调用方后续看到的引用变更不会反向污染
    已经返回的结果（也避免直接暴露可变的内存行）。
    """
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> dict[str, Any]:
        with store.lock:
            result = fn(*args, **kwargs)
            if isinstance(result, dict) and "entry" in result and result["entry"] is not None:
                result["entry"] = copy.deepcopy(result["entry"])
            return result
    return wrapper


@_locked_write
def set_artisan_craft_category(artisan_id: int, craft_category_id: int) -> dict[str, Any]:
    """传承人关联技艺分类：每位传承人属于特定技艺门类。"""
    artisan = store.find("artisan", artisan_id)
    if artisan is None:
        return {"ok": False, "message": f"传承人 {artisan_id} 不存在"}
    category = store.find("craft_category", craft_category_id)
    if category is None:
        return {"ok": False, "message": f"技艺分类 {craft_category_id} 不存在"}
    artisan["所属门类"] = category.get("门类名称", "")
    artisan["门类ID"] = craft_category_id
    return {"ok": True, "message": f"传承人 {artisan.get('姓名')} 已关联技艺门类 {category.get('门类名称')}", "entry": artisan}


@_locked_write
def set_apprentice_artisan(apprentice_id: int, artisan_id: int) -> dict[str, Any]:
    """学徒关联传承人：学徒拜在某传承人门下。"""
    apprentice = store.find("apprentice", apprentice_id)
    if apprentice is None:
        return {"ok": False, "message": f"学徒 {apprentice_id} 不存在"}
    artisan = store.find("artisan", artisan_id)
    if artisan is None:
        return {"ok": False, "message": f"传承人 {artisan_id} 不存在"}
    apprentice["师傅ID"] = artisan_id
    apprentice["师傅姓名"] = artisan.get("姓名", "")
    return {"ok": True, "message": f"学徒 {apprentice.get('学徒姓名')} 已拜师 {artisan.get('姓名')}", "entry": apprentice}


@_locked_write
def set_skill_card_category(skill_card_id: int, craft_category_id: int) -> dict[str, Any]:
    """技艺图谱引用技艺分类：每个技艺卡片归入特定门类。"""
    card = store.find("skill_card", skill_card_id)
    if card is None:
        return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
    category = store.find("craft_category", craft_category_id)
    if category is None:
        return {"ok": False, "message": f"技艺分类 {craft_category_id} 不存在"}
    card["所属门类"] = category.get("门类名称", "")
    card["门类ID"] = craft_category_id
    return {"ok": True, "message": f"技艺 {card.get('技艺名称')} 已归入门类 {category.get('门类名称')}", "entry": card}


@_locked_write
def set_raw_material_skill(raw_material_id: int, skill_card_id: int) -> dict[str, Any]:
    """原材料关联技艺图谱：原料服务于特定技艺。"""
    material = store.find("raw_material", raw_material_id)
    if material is None:
        return {"ok": False, "message": f"原料 {raw_material_id} 不存在"}
    card = store.find("skill_card", skill_card_id)
    if card is None:
        return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
    material["服务技艺ID"] = skill_card_id
    material["服务技艺名称"] = card.get("技艺名称", "")
    return {"ok": True, "message": f"原料 {material.get('原料名称')} 已关联技艺 {card.get('技艺名称')}", "entry": material}


@_locked_write
def set_tooling_skill(tooling_id: int, skill_card_id: int) -> dict[str, Any]:
    """工具器械关联技艺图谱。"""
    tool = store.find("tooling", tooling_id)
    if tool is None:
        return {"ok": False, "message": f"工具 {tooling_id} 不存在"}
    card = store.find("skill_card", skill_card_id)
    if card is None:
        return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
    tool["关联技艺ID"] = skill_card_id
    tool["关联技艺名称"] = card.get("技艺名称", "")
    return {"ok": True, "message": f"工具 {tool.get('工具名称')} 已关联技艺 {card.get('技艺名称')}", "entry": tool}


@_locked_write
def set_creation_work_relations(creation_work_id: int, skill_card_id: int, artisan_id: int) -> dict[str, Any]:
    """作品创作关联技艺图谱和传承人：谁用什么技艺创作了什么。"""
    work = store.find("creation_work", creation_work_id)
    if work is None:
        return {"ok": False, "message": f"作品 {creation_work_id} 不存在"}
    card = store.find("skill_card", skill_card_id)
    if card is None:
        return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
    artisan = store.find("artisan", artisan_id)
    if artisan is None:
        return {"ok": False, "message": f"传承人 {artisan_id} 不存在"}
    work["技艺ID"] = skill_card_id
    work["技艺名称"] = card.get("技艺名称", "")
    work["创作者ID"] = artisan_id
    work["创作者姓名"] = artisan.get("姓名", "")
    return {"ok": True, "message": f"作品 {work.get('作品名称')} 已关联技艺 {card.get('技艺名称')} 与传承人 {artisan.get('姓名')}", "entry": work}


@_locked_write
def set_authentication_work(authentication_id: int, creation_work_id: int) -> dict[str, Any]:
    """作品认证关联作品：认证针对特定作品。"""
    auth = store.find("authentication", authentication_id)
    if auth is None:
        return {"ok": False, "message": f"认证 {authentication_id} 不存在"}
    work = store.find("creation_work", creation_work_id)
    if work is None:
        return {"ok": False, "message": f"作品 {creation_work_id} 不存在"}
    auth["作品ID"] = creation_work_id
    auth["作品名称"] = work.get("作品名称", "")
    return {"ok": True, "message": f"认证 {auth.get('认证类型')} 已关联作品 {work.get('作品名称')}", "entry": auth}


@_locked_write
def set_exhibition_relations(exhibition_id: int, creation_work_ids: list[int], artisan_ids: list[int]) -> dict[str, Any]:
    """展览策划关联作品和传承人。"""
    exh = store.find("exhibition", exhibition_id)
    if exh is None:
        return {"ok": False, "message": f"展览 {exhibition_id} 不存在"}
    exh["展品ID列表"] = creation_work_ids
    exh["传承人ID列表"] = artisan_ids
    works = [store.find("creation_work", wid) for wid in creation_work_ids]
    artisans = [store.find("artisan", aid) for aid in artisan_ids]
    exh["展品名称"] = [w.get("作品名称") if w else "?" for w in works]
    exh["参展传承人"] = [a.get("姓名") if a else "?" for a in artisans]
    return {"ok": True, "message": f"展览 {exh.get('展览主题')} 已关联 {len(creation_work_ids)} 件作品与 {len(artisan_ids)} 位传承人", "entry": exh}


@_locked_write
def set_training_plan_relations(training_plan_id: int, workshop_id: int, artisan_id: int) -> dict[str, Any]:
    """培训方案关联传习所和传承人。"""
    plan = store.find("training_plan", training_plan_id)
    if plan is None:
        return {"ok": False, "message": f"培训方案 {training_plan_id} 不存在"}
    ws = store.find("workshop", workshop_id)
    if ws is None:
        return {"ok": False, "message": f"传习所 {workshop_id} 不存在"}
    artisan = store.find("artisan", artisan_id)
    if artisan is None:
        return {"ok": False, "message": f"传承人 {artisan_id} 不存在"}
    plan["传习所ID"] = workshop_id
    plan["传习所名称"] = ws.get("场所名称", "")
    plan["师傅ID"] = artisan_id
    plan["师傅姓名"] = artisan.get("姓名", "")
    return {"ok": True, "message": f"培训方案 {plan.get('课程名称')} 已关联传习所与传承人", "entry": plan}


@_locked_write
def set_field_survey_category(field_survey_id: int, craft_category_id: int) -> dict[str, Any]:
    """田野调查关联技艺分类。"""
    survey = store.find("field_survey", field_survey_id)
    if survey is None:
        return {"ok": False, "message": f"田野调查 {field_survey_id} 不存在"}
    category = store.find("craft_category", craft_category_id)
    if category is None:
        return {"ok": False, "message": f"技艺分类 {craft_category_id} 不存在"}
    survey["技艺门类ID"] = craft_category_id
    survey["技艺门类名称"] = category.get("门类名称", "")
    return {"ok": True, "message": f"田野调查 {survey.get('调查地点')} 已关联门类 {category.get('门类名称')}", "entry": survey}


@_locked_write
def set_digitization_skill(digitization_id: int, skill_card_id: int) -> dict[str, Any]:
    """数字化采集关联技艺图谱。"""
    digi = store.find("digitization", digitization_id)
    if digi is None:
        return {"ok": False, "message": f"数字化采集 {digitization_id} 不存在"}
    card = store.find("skill_card", skill_card_id)
    if card is None:
        return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
    digi["技艺ID"] = skill_card_id
    digi["技艺名称"] = card.get("技艺名称", "")
    return {"ok": True, "message": f"数字化采集 {digi.get('资源类型')} 已关联技艺 {card.get('技艺名称')}", "entry": digi}


@_locked_write
def set_ip_right_relations(ip_right_id: int, creation_work_id: int | None = None, skill_card_id: int | None = None) -> dict[str, Any]:
    """知识产权关联作品或技艺。"""
    ipr = store.find("ip_right", ip_right_id)
    if ipr is None:
        return {"ok": False, "message": f"知识产权 {ip_right_id} 不存在"}
    if creation_work_id:
        work = store.find("creation_work", creation_work_id)
        if work is None:
            return {"ok": False, "message": f"作品 {creation_work_id} 不存在"}
        ipr["作品ID"] = creation_work_id
        ipr["作品名称"] = work.get("作品名称", "")
    if skill_card_id:
        card = store.find("skill_card", skill_card_id)
        if card is None:
            return {"ok": False, "message": f"技艺卡片 {skill_card_id} 不存在"}
        ipr["技艺ID"] = skill_card_id
        ipr["技艺名称"] = card.get("技艺名称", "")
    return {"ok": True, "message": f"知识产权 {ipr.get('权利类型')} 已关联相应实体", "entry": ipr}


@_locked_write
def set_evaluation_relations(evaluation_id: int, artisan_id: int | None = None, craft_category_id: int | None = None) -> dict[str, Any]:
    """传承评估关联传承人或技艺分类。"""
    ev = store.find("evaluation", evaluation_id)
    if ev is None:
        return {"ok": False, "message": f"评估 {evaluation_id} 不存在"}
    if artisan_id:
        artisan = store.find("artisan", artisan_id)
        if artisan is None:
            return {"ok": False, "message": f"传承人 {artisan_id} 不存在"}
        ev["传承人ID"] = artisan_id
        ev["传承人姓名"] = artisan.get("姓名", "")
    if craft_category_id:
        category = store.find("craft_category", craft_category_id)
        if category is None:
            return {"ok": False, "message": f"技艺分类 {craft_category_id} 不存在"}
        ev["门类ID"] = craft_category_id
        ev["门类名称"] = category.get("门类名称", "")
    return {"ok": True, "message": f"评估 {ev.get('评估对象')} 已关联相应实体", "entry": ev}


@_locked_write
def set_emer_rescue_category(emer_rescue_id: int, craft_category_id: int) -> dict[str, Any]:
    """濒危抢救关联技艺分类。"""
    rescue = store.find("emer_rescue", emer_rescue_id)
    if rescue is None:
        return {"ok": False, "message": f"濒危抢救 {emer_rescue_id} 不存在"}
    category = store.find("craft_category", craft_category_id)
    if category is None:
        return {"ok": False, "message": f"技艺分类 {craft_category_id} 不存在"}
    rescue["门类ID"] = craft_category_id
    rescue["门类名称"] = category.get("门类名称", "")
    return {"ok": True, "message": f"濒危抢救 {rescue.get('濒危等级')} 已关联门类 {category.get('门类名称')}", "entry": rescue}


# ── 跨模块读操作：总览 ────────────────────────────────────────────


def module_overview_with_refs() -> dict[str, Any]:
    """返回带跨模块引用信息的总览。"""
    overview = store.overview()
    cross_links = {
        "artisan_with_category": sum(1 for r in store.rows("artisan") if r.get("门类ID")),
        "apprentice_with_artisan": sum(1 for r in store.rows("apprentice") if r.get("师傅ID")),
        "skill_card_with_category": sum(1 for r in store.rows("skill_card") if r.get("门类ID")),
        "raw_material_with_skill": sum(1 for r in store.rows("raw_material") if r.get("服务技艺ID")),
        "tooling_with_skill": sum(1 for r in store.rows("tooling") if r.get("关联技艺ID")),
        "creation_work_with_relations": sum(1 for r in store.rows("creation_work") if r.get("技艺ID") and r.get("创作者ID")),
        "authentication_with_work": sum(1 for r in store.rows("authentication") if r.get("作品ID")),
    }
    overview["cross_links"] = cross_links
    return overview


# ── 批量关联预置数据（一次调用建立所有种子数据间的引用）─────────

def bootstrap_cross_references() -> dict[str, Any]:
    """为种子数据批量建立跨模块引用关系。"""
    results = []

    # artisan[1-3] → craft_category[1-3]
    for i in (1, 2, 3):
        r = set_artisan_craft_category(i, i)
        results.append(r)

    # apprentice[1-3] → artisan[1-3]
    for i in (1, 2, 3):
        r = set_apprentice_artisan(i, i)
        results.append(r)

    # skill_card[1-3] → craft_category[1-3]
    for i in (1, 2, 3):
        r = set_skill_card_category(i, i)
        results.append(r)

    # raw_material[1-3] → skill_card[1-3]
    for i in (1, 2, 3):
        r = set_raw_material_skill(i, i)
        results.append(r)

    # tooling[1-3] → skill_card[1-3]
    for i in (1, 2, 3):
        r = set_tooling_skill(i, i)
        results.append(r)

    # creation_work[1-3] → skill_card[1-3] + artisan[1-3]
    for i in (1, 2, 3):
        r = set_creation_work_relations(i, i, i)
        results.append(r)

    # authentication[1-3] → creation_work[1-3]
    for i in (1, 2, 3):
        r = set_authentication_work(i, i)
        results.append(r)

    # exhibition[1] → creation_work[1,2] + artisan[1,2]
    r = set_exhibition_relations(1, [1, 2], [1, 2])
    results.append(r)

    # training_plan[1] → workshop[1] + artisan[1]
    r = set_training_plan_relations(1, 1, 1)
    results.append(r)

    # field_survey[1] → craft_category[1]
    r = set_field_survey_category(1, 1)
    results.append(r)

    # digitization[1] → skill_card[1]
    r = set_digitization_skill(1, 1)
    results.append(r)

    # ip_right[1] → creation_work[1] + skill_card[1]
    r = set_ip_right_relations(1, 1, 1)
    results.append(r)

    # evaluation[1] → artisan[1] + craft_category[1]
    r = set_evaluation_relations(1, 1, 1)
    results.append(r)

    # emer_rescue[1] → craft_category[1]
    r = set_emer_rescue_category(1, 1)
    results.append(r)

    ok_count = sum(1 for r in results if r["ok"])
    return {"ok": True, "total": len(results), "success": ok_count, "details": results}