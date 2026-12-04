
<div align="center">

![:name](https://count.getloli.com/@astrbot_plugin_cube?name=astrbot_plugin_cube&theme=minecraft&padding=6&offset=0&align=top&scale=1&pixelated=1&darkmode=auto)

# astrbot_plugin_cube

_✨ 三阶魔方 ✨_

[![License](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](https://www.gnu.org/licenses/agpl-3.0.html)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![AstrBot](https://img.shields.io/badge/AstrBot-3.4%2B-orange.svg)](https://github.com/Soulter/AstrBot)

</div>

## 🤝 介绍

在 AstrBot 面板上比较三阶魔方还原算法。插件内置 Kociemba 两阶段、Thistlethwaite 四阶段、CFOP、层先法、Petrus、ZZ、Roux 和限时 IDA*，也可分段练习或在群聊里手动转动魔方。

## 📦 安装

在astrbot的插件市场搜索astrbot_plugin_cube，点击安装即可

## ⌨️ 使用说明

在 AstrBot 面板中打开「三阶魔方」，点击「打乱」开始。首次转面时开始计时。

- **转动魔方**。拖动外层或点击底部两排转面键。拖动中心块或魔方外的空白处可调整视角，右侧可撤销或重置。
- **自动还原**。点转面键左侧的「分段还原」练习按层推进，查看哪些块归位或翻正。点右侧的「完整还原」可一次解完，转法显示在转面键上方。可在插件配置中切换「默认还原算法」，默认是 Kociemba 两阶段。
- **智能运镜**。播放公式或自动还原时，以白底黄顶为基准，允许小幅侧倾。转底层时会从下方露出白色底面。用左侧摄像机图标开关，播放期间可拖动视角或按方向键接管。
- **播放速度**。快捷公式、分段还原和完整还原统一按每个 OBTM 步 300 毫秒播放，转面约占 240 毫秒，运镜可跨步衔接。可在前端 `views/cube/view-config.js` 调整 `playbackStepDurationMs` 和 `playbackMotionFraction`。
- **步数**。棋盘和算法比拼统一采用 WCA 三阶最少步项目的 OBTM。顺时针 90°、逆时针 90° 和半圈 180° 都计一步。视角变化计零步，打乱清零，撤销会扣回对应步数。[WCA 规则 E2d](https://www.worldcubeassociation.org/regulations/#E2d)
- **选择算法与比拼**。点右侧工具栏最上方的面板图标展开算法栏，点算法名即可用它还原当前局面。原右侧柱形图入口移至算法栏底部，点「算法比拼」即可对比当前局面的解法、步数和用时。在插件配置的「启用算法」中勾选列表和比拼使用的算法，默认启用除 IDA* 外的七种。解法按固定朝向换算为六面转动，计时包含求解及记号换算。查看比拼结果后可在同一局面继续操作。
- **求解超时**。在插件配置中用「每种算法求解超时（秒）」设置上限，默认为 10 秒，包含求解器启动和准备时间。在算法比拼中，每种算法单独计时，超时后继续下一种。完整还原或分段还原超时会保留当前局面。
- **IDA* 最短解**。勾选后可设为默认还原算法，也可参加比拼。求解成功时显示已验证的最短解，超时则显示「搜索超时」和耗时。
- **使用公式**。电脑和手机都可点左侧面板图标展开或收起「快捷公式」。选择「录入公式」，转完后确认并命名，即可保存自己的公式。
- **在群聊里玩**。发送 `魔方` 或 `cb` 查看命令。试试 `/cb 转动 R U R' U'`，其中 `'` 表示逆时针转，`2` 表示转半圈。

重载插件会清空当前游戏进度。

Petrus 按「小块 → 扩大块 → 棱块定向」推进，ZZ 用 EOLine 开局，之后用 U、R、L 完成前两层。两种实现使用 OLL 和 PLL 收尾。Roux 按「左右两块 → 顶层角块 → 最后六棱」推进，其中 M 中层转动换算为外层转动后计步。

## 💡 界面展示

<img width="75%" alt="三阶魔方与展开的右侧算法栏" src="screenshot.png" />

## 👥 贡献指南

- 🌟 Star 这个项目！（点右上角的星星，感谢支持！）
- 🐛 提交 Issue 报告问题
- 💡 提出新功能建议
- 🔧 提交 Pull Request 改进代码

## 📌 注意事项

- 想第一时间得到反馈的可以来插件反馈群（QQ群）：460973561（不点star不给进）

## 🤝 鸣谢

本插件的的核心代码来源于：
[https://github.com/initialencounter/cube](https://github.com/initialencounter/cube)

四阶段方案参考 [Thistlethwaite's 52-move algorithm](https://www.jaapsch.net/puzzles/thistle.htm)。
CFOP 由 [PyCuber](https://github.com/adrianliaw/PyCuber) 提供，层先法由 [magiccube](https://github.com/trincaog/magiccube) 提供。
