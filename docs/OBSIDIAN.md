# Obsidian 手动导入与导出

导入在没有 `--apply` 时只读预览。报告区分就绪、重复和冲突。可为报告指定一个新的路径。已有数据和输入文件均保留。正文与双链继续在 Obsidian 中编辑。未采用下方属性格式的既有笔记，需要先核对实际模板。

## 作物

```yaml
---
type: crop
id: demo-crop
name: 测试作物
category: 测试类别
aliases: []
priority: false
---
```

## 资料索引

```yaml
---
type: source
id: sample-source
title: 测试资料索引
kind: guidance
url: https://example.org/
access: index
license: 待核实
---
```

资料类型可用 `guidance`、`local_standard`、`national_standard`、`industry_standard`、`research`、`practice`、`tradition`、`community`。可选属性包括 `publisher`、`authors`、`publication_date`、`standard_number`、`doi`、`region`、`standard_status` 和 `notes`。

## 协议

从协议详情下载 Markdown、CSV 或 JSON，作为协议输入示例。Markdown 属性中的 `ogp` 是完整协议。 `evidence` 包含字段路径、来源标识和章节定位。导入前确保作物和资料索引已经存在。先导入父协议的各版本，再导入依赖它的分支。目标数据库必须能找到完全匹配的父版本。导入新协议时指定现有账户为所有者。导入后应用按私密草稿保存，专业审核状态须重新确认。

下载 Markdown 时在属性后保留标题。导出的文件由用户手动放到目标知识库中。
