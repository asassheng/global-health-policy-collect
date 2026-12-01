# 用 Codex 从控烟政策网页整理出三行数据

**课堂问题：怎样让三行 CSV 里的每一段话都能追溯到原网页？** 让 Codex 先辨认网页栏目，再运行提取程序，最后检查网页标题与正文的边界。全程使用 Python 3.9 或更高版本的标准库。

## 第一次演示

下载本仓库，解压，在 Codex 中打开本项目目录。复制 [第一条课堂提示词](PROMPT.md)，让 Codex 打开原创虚构样页，预测会采到的文字，再检查实际 CSV。若手动运行，命令如下：

```bash
python collect.py demo
```

得到 `outputs/demo/policies.csv`。请学生指出为什么导航、右侧栏和下一个主题的段落没有进入正文。示例没有真实采集日期，文件中保留 `source_mode=demo`。

## 采集三国真实资料

在同一个项目中使用提示词的第二段，或运行：

```bash
python collect.py live
```

若 Windows 上的 Python 报 HTTPS 或 SSL 模块加载失败，请让 Codex 先运行 `python -c "import ssl; print(ssl.OPENSSL_VERSION)"`。激活对应的 Conda 环境，或让 Codex 改用已能输出 OpenSSL 版本的 Python，再运行实时采集。离线练习不需要 SSL。

程序读取 Tobacco Control Laws 的 [新加坡](https://www.tobaccocontrollaws.org/legislation/singapore/summary)、[马来西亚](https://www.tobaccocontrollaws.org/legislation/malaysia/summary)、[菲律宾](https://www.tobaccocontrollaws.org/legislation/philippines/summary) Summary 页。先核对 robots.txt，按顺序访问固定页面，每次请求间隔至少三秒。三个国家全部成功才写入 `outputs/live/policies.csv`。上一轮的文件会在失败后保留，请以本轮命令输出判断是否成功。

|CSV 字段|学生核对的内容|
|---|---|
|country、url|国家名与完整 Summary 网址|
|topic_text|Smoke Free Places 标题之后、下一栏目标题之前的全部段落|
|updated_date、accessed_date|网站标注的更新时间、采集日期（实时模式使用 UTC 日期）|
|source_mode、credit|本次运行采用的来源类型、供稿机构与站点|

已有经许可保存的 HTML 快照时，把三个文件命名为 `singapore.html`、`malaysia.html`、`philippines.html` 并放入同一目录。例如，针对 **2026-12-01** 实际采集的快照：

```bash
python collect.py snapshots --snapshots "你的快照目录" --accessed-date 2026-12-01
```

此模式读取本地文件，输出 `outputs/snapshots/policies.csv`。换用其他日期采集的快照时请填写那次的原始采集日期。课堂预演使用三份实际快照获得三行，网页更新日期依次为 2025-01-01、2025-04-01、2022-05-23。

2026-12-01 的课堂预演也通过实时模式访问了上述三个来源。逐国核对后的专题正文、网页更新时间和网址，均与同日保存的快照一致。

## 把 CSV 交给分析项目

打开 [配套项目：用 Codex 分析政策摘要](https://github.com/asassheng/global-health-policy-analysis)，使用本项目生成的专题 CSV。请一位同学选一国，从采集表的链接回到网页，核对原文首句、末句和更新时间。

真实网页材料来自 Campaign for Tobacco-Free Kids 的 Tobacco Control Laws。公开仓库包含教学代码、原创样页和来源链接。下载使用网站材料时请参阅[版权及使用条件](https://www.tobaccofreekids.org/copyright)。
