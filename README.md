
<div align="center">

![:name](https://count.getloli.com/@astrbot_plugin_cube?name=astrbot_plugin_cube&theme=minecraft&padding=6&offset=0&align=top&scale=1&pixelated=1&darkmode=auto)

# astrbot_plugin_cube

_✨ 魔方插件 ✨_  

[![License](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](https://www.gnu.org/licenses/agpl-3.0.html)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![AstrBot](https://img.shields.io/badge/AstrBot-3.4%2B-orange.svg)](https://github.com/Soulter/AstrBot)

</div>

## 🤝 介绍

魔方插件，支持三阶魔方，可多人参与

## 📦 安装

在astrbot的插件市场搜索astrbot_plugin_cube，点击安装即可

## ⌨️ 使用说明

游戏进度保存在内存中，插件重载后会清空。

网页端沿外层拖动时，外层会跟随转动，松手后吸附到最近的 90° 位置。沿中间行或列拖动棱块、拖动任一面的中心块或魔方外的区域，均可调整视角。魔方下方两排按钮分别执行正转和反转。左侧工具栏可开启视角自转或返回推荐的等轴测视角。右侧步数下方依次是重置、打乱和撤回上一步，重置与打乱需要确认。桌面布局的公式列表位于右侧。

网页自转速度和公式播放速度可在 [`view-config.js`](views/cube/view-config.js) 中调整。

转面按钮左侧的闪光图标每次完成一个可验证的还原目标，例如让底层棱块归位，或让顶层角块翻正。右侧带勾的方块图标会按当前局面计算完整解法。两者都在当前魔方上播放转面动画，并在转面按钮上方显示转法和说明。没有配置对话模型或模型暂不可用时，仍可执行转法并查看内置说明。

插件配置可选择 LLM 提供商和设置 AI 超时时间。提供商留空时使用 AstrBot 的默认对话提供商，超时滑条范围为 1 到 120 秒，默认为 45 秒。

网页顶部状态旁显示当前朝向屏幕的正面颜色。快捷公式和底部转面键按当前视角确定各面的方向，执行公式时使用点击瞬间的朝向。

手动转动、快捷公式、录入公式和 AI 转法共用转面按钮上方的操作行，AI 说明显示在操作行下方。

手机端可用左侧工具栏的面板图标展开或收起公式，公式列表独立滚动。底部转面键支持连续输入，快速双击同一个键会转动 180°。

在公式列表底部选择「录入公式」，可以使用转面按钮或拖动魔方来录入。录入按开始时的朝向记号，转动只在网页上预览。确认后输入名称即可保存，也可以撤回一步或取消整段录入。

### 命令表

发送 `魔方` 或 `cb` 查看子命令列表。
| 命令 | 说明 | 
| --- | --- | 
| `魔方 状态` | 查看当前魔方状态 |
| `魔方 转动 <转动序列或公式名>` | 
| `魔方 打乱` | 随机打乱魔方，首次转动时开始计时 |
| `魔方 重置` | 将魔方恢复到初始状态 |
| `魔方 撤销` | 撤销上一次操作 | 
| `魔方 公式` | 列出已保存的公式 | 

### 操作符

| 操作符 | 描述 |
|----------|---------|
| F、f | 转动正面（forword）  |
| B、b | 转动背面（back）  |
| L、l | 转动左面（left）  |
| R、r | 转动右面（right）  |
| U、u | 转动上面（up） |
| D、d | 转动下面（down）  |

- 大小写区别：大写为顺时针转动，小写为逆时针转动

- 示例：`/cb 转动 R U R' U'`（`'` 表示逆时针转动，`2` 表示转动两次）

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
