# Rebase Slate

领域 AI Infra 与底层算法  
子方向 训练与批推理数值对齐  
规格 small

## 功能模块

| 编号 | 模块 | 职责 | 核心文件 | 测试文件 |
| --- | --- | --- | --- | --- |
| M1 | 回放和输入契约 | 请求路由、字段校验、正常回执及错误恢复 | `rebase_slate/stream/session.py`、`rebase_slate/stream/lines.py`、`rebase_slate/stream/client.py`、`rebase_slate/stream/replay.py` | `tests/test_cli.py`、`tests/test_contract.py`、`tests/test_framing.py`、`tests/test_operator.py` |
| M2 | 更新及批预测 | 各坐标适配器、审核样本投影与精确界限 | `rebase_slate/numeric/projection.py`、`rebase_slate/numeric/audit.py`、`rebase_slate/numeric/fragments.py` | `tests/test_numerics.py`、`tests/test_audit_batch.py` |
| M3 | 签发和领取 | 审核轮转下的班次、出票及工作进程访问 | `rebase_slate/slate/campaign.py`、`rebase_slate/slate/book.py`、`rebase_slate/slate/report.py` | `tests/test_campaign.py`、`tests/test_ticket_lifecycle.py` |

## 边界用例

| 编号 | 输入 | 对外行为 | 处理位置 | 验证 |
| --- | --- | --- | --- | --- |
| TRAP-31 | 当行非法 JSON 后发送正常请求 | 仅本行失败，后续回执仍正常 | `rebase_slate/__main__.py` | `tests/test_cli.py::TestEntry::test_bad_json_continues` |
| TRAP-39 | 带符号输出恰在两侧界限 | 两侧等值均可通过，越界失败 | `rebase_slate/numeric/projection.py` | `tests/test_numerics.py::TestNumerical::test_limit_endpoint` |
| TRAP-41 | 审核行名称重复 | 整次换样拒绝，旧版继续服务 | `rebase_slate/slate/campaign.py` | `tests/test_campaign.py::TestCampaign::test_duplicate_audit_atomic` |
| TRAP-44 | 已签发的名称再次申请 | 保留原票并拒绝重复票名 | `rebase_slate/slate/campaign.py` | `tests/test_campaign.py::TestCampaign::test_issued_name_is_spent` |
| TRAP-34 | 单条记录超过读取上限后发送下一条记录 | 大记录按一条拒收，下一条正常预测 | `rebase_slate/stream/lines.py` | `tests/test_framing.py::TestBoundedCapture::test_large_capture_drained_before_next_object` |
