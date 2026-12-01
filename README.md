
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

```

## ⌨️ 使用说明

游戏进度保存在内存中，插件重载后会清空。

网页端沿外层拖动时，外层会跟随转动，松手后吸附到最近的 90° 位置。沿中间行或列拖动棱块、拖动任一面的中心块或魔方外的区域，均可调整视角。魔方下方两排按钮分别执行正转和反转。标题下方依次是打乱、撤销、重置魔方、视角自转和回到推荐视角，桌面布局的公式列表位于右侧。

网页自转速度和公式播放速度可在 [`view-config.js`](views/cube/view-config.js) 中调整。

网页左下角显示当前朝向屏幕的正面颜色。快捷公式和底部转面键按当前视角确定各面的方向，执行公式时使用点击瞬间的朝向。

### 命令表

发送 `魔方` 或 `cb` 查看子命令列表。
| 命令 | 说明 | 
| --- | --- | 
| `魔方 状态` | 查看当前魔方状态 |
| `魔方 转动 <转动序列或公式名>` | 
| `魔方 打乱` | 随机打乱魔方并开始计时 | 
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
