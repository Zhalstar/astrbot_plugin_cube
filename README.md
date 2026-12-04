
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

- **转动魔方**。拖动外层或点击底部转面键。拖动中心块或空白处可调整视角，右侧可撤回、打乱或重置。
- **还原魔方**。底部左侧的「分段还原」会提示本次归位或翻正的块，右侧的「完整还原」会一次解完。左侧摄像机图标可开关智能运镜。
- **选择算法与比拼**。点右侧第二行图标展开算法栏。点算法名即可用它还原，点列表底部的「算法比拼」可比较同一局面的解法、步数和用时。可在插件配置中勾选要启用的算法。
- **使用公式**。点左侧第二行图标展开「快捷公式」。点公式名即可播放，也可通过「录入公式」保存自己的转法。
- **在群聊里玩**。发送 `魔方` 或 `cb` 查看命令，例如 `/cb 转动 R U R' U'`。

重载插件会清空当前游戏进度。

## 💡 还原算法

| 算法 | 特点 | 插件实现 |
| --- | --- | --- |
| Kociemba 两阶段 | 默认算法，适合日常自动还原 | 第一阶段调整角棱朝向并将中层棱块移入对应层，第二阶段在较小的状态空间内完成块的位置排列。使用预计算的剪枝表。 |
| Thistlethwaite 四阶段 | 逐步减少允许的转法 | 双向搜索依次达到四个阶段的目标，最后只用外层半圈转动完成还原。 |
| CFOP | 常见的速拧方法，可观察角棱成对插入 | 由 PyCuber 依次完成底层十字、前两层配对（F2L）、顶层定向（OLL）和顶层换位（PLL）。 |
| 层先法 | 目标直观，适合入门 | 使用 magiccube 的基础求解器，按底层、中层、顶层逐层还原。 |
| Petrus | 从还原小块开始，逐步扩大 | 构建 2×2×2 小块并扩成 2×2×3，调整其余棱块的朝向，完成前两层后用 OLL 和 PLL 收尾。 |
| ZZ | 先调整棱块朝向，简化后续转法 | 用 EOLine 完成棱块定向和底层两棱归位，主要用 U、R、L 完成前两层，再用 OLL 和 PLL 收尾。 |
| Roux（桥式） | 先构建左右两块，最后处理剩余六条棱 | 两块完成后还原顶层角块，最后用 U 和中层 M 转动完成剩余部分。显示和计步前会将中层转动换算为外层转动。 |
| IDA\*（最短解） | 成功时可证明步数最短，复杂局面容易超时，默认关闭 | 用预计算的局部状态距离表剪枝，逐步提高搜索深度上限，找到最短解后返回。 |

游戏和比拼统一使用外层转动计数（OBTM），同一面转四分之一圈或半圈都计一步。[WCA 规则 E2d](https://www.worldcubeassociation.org/regulations/#E2d)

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

- 主体框架来源于：
[https://github.com/initialencounter/cube](https://github.com/initialencounter/cube)

- 四阶段方案参考 [Thistlethwaite's 52-move algorithm](https://www.jaapsch.net/puzzles/thistle.htm)。
- CFOP 由 [PyCuber](https://github.com/adrianliaw/PyCuber) 提供。
- 层先法由 [magiccube](https://github.com/trincaog/magiccube) 提供。
