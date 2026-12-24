# 来源与分工

初版实现、合成商店、样例测试和说明由 OpenAI Codex 按作品集需求生成。Git 作者为仓库维护账号。没有连接真实网店、订单、支付系统或用户账号。

- [Midscene.js](https://github.com/web-infra-dev/midscene) 启发了自然语言浏览器测试场景。这里自行实现受限动作选择、模拟交易账本和独立校验，没有复制上游代码，也没有使用其视觉定位引擎。
- [Playwright](https://github.com/microsoft/playwright-python) 驱动隔离浏览器。[LangGraph](https://github.com/langchain-ai/langgraph) 编排状态图。按钮选择基于可访问名称。
- 可选的[火山方舟 Chat API](https://www.volcengine.com/docs/82379/1494384) 只接收内置的合成任务文本。模型无法指定 URL、选择器或脚本。
