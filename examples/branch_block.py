"""只读支流的数据块：带 id / 来源 / 时间 / 不可信标记。

注入位置必须在缓存边界之后，不能拼进 system prompt。
"""


def build_branch_block(branch_id, data, source, fetched_at=None, stale=False):
    if not branch_id:
        raise ValueError("branch_id 必填")
    return {
        "id": branch_id,
        "kind": "read_only_branch_data",
        "untrusted": True,
        "source": source,
        "fetched_at": fetched_at,
        "stale": bool(stale),
        "data": data,
    }
