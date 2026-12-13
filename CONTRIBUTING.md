# 维护 Orbitloom

[使用手册](docs/guide.md) · [更新记录](CHANGELOG.md) · [提交问题](https://github.com/keson1521/Orbitloom/issues)

## 从哪里改

| 范围 | 入口 |
| --- | --- |
| 页面、主题、日程 | web/App.vue、web/Board.vue、web/Calendar.vue、web/studio.css、web/preferences.ts |
| 任务模型与写入 | web/model.ts、src/main.rs。不同视图共享同一条任务，写入校验事件编号与版本 |
| 日记 | src/diary.rs 调度，src/diary_sync.py 处理解析、冲突与回写 |
| 本地速记和智能对话 | web/assist.ts、src/assistant.rs |
| 购物回执 | src/books.rs、src/books.py |
| 命令行 | src/bin/zhixu-cli.rs。沿用 zhixu 命令名以保持脚本兼容 |

## 验证改动

在项目根目录执行。Rust 编译时嵌入 dist 和 Python 源码，应先构建前端，后构建服务。

```sh
npm ci
npm run build
cargo build --release --locked
node tests/quick.cjs
python3 tests/book_test.py
python3 tests/diary_test.py
```

日记集成测试使用临时目录和独立端口，记账测试使用内存数据库与模拟响应。手动试用可运行 `PORT=18990 ZH_DB="$PWD/private/demo.db" ./target/release/zhixu`，此模式不连接正式日记和账本。

## 可选记账适配器

仅在默认服务模式下，设置 `ORBITLOOM_BOOKS` 为自己审阅过的 Python 文件绝对路径。程序会执行该文件，切勿指向下载的未知脚本。导出 `call(method, args)`，返回解包后的字典。凭证放在仓库之外。参考 `tests/book_test.py` 的模拟实现，先使用测试账本。

- `query_transactions` 返回 total_count 和 transactions，每笔含 id、amount、currency、account_name、category_name、comment、time。当前匹配采用 CNY 和 UTC+8。
- `add_transaction` 必须支持 dry_run。预检成功返回 success 和 dry_run 均为真，只有正式调用才允许写入。写后重新查询，疑似重复的记录需人工核对。
- 网页的账户和分类列表在 web/preferences.ts。使用前确保名称与自己的账本相符。撤销或修正已入账事项不会自动删除原交易。

## 版本与协作

- 提交问题时附系统、浏览器、复现步骤、期待结果和实际结果。请用虚构任务复现，勿附日记、账单、密钥或真实数据库。
- 改动数据结构前先验证旧库副本的迁移和恢复。发布前在干净目录构建，更新 CHANGELOG，检查 git 暂存列表与截图。
- 优先改进方向包括可视化选取日记目录、同步前差异预览、账本适配器配置向导。这些属于计划，尚未交付。
- 仓库公开供浏览与学习，尚未为原创代码指定开源许可证。第三方依赖保留各自授权。
