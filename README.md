# 小芽 XiaoYa Studio

Windows 11 / 10 x64 桌面陪伴应用 · 4.4.1

小芽、森林学者和屿川可以在桌面散步、坐在窗口边、回房间休息。你可以和角色打字或语音交流，审核自己教的问答，再训练本地 Transformer 识别相似问法。

![小芽的房间](docs/起居40_22.png)

## 安装与启动

1. 打开仓库的 **Releases**，下载 `XiaoYaStudio-4.4.1-win64.exe` 和同名 `.sha256` 校验文件。GitHub 自动生成的 Source code 压缩包是源码。
2. 预留至少 2 GB 空间。可用 PowerShell 的 `Get-FileHash .\XiaoYaStudio-4.4.1-win64.exe -Algorithm SHA256` 与校验文件对比。安装程序未做代码签名。
3. 双击安装到 `%LOCALAPPDATA%\XiaoYaStudio\4.4.1`，选择启动。后续双击桌面「小芽 4.4.1」或安装目录下的 `start.cmd`。同版本重复运行会使用已有目录。

安装包内含独立 Python、Qt、离线语音与内置图集。推荐 Windows x64、.NET Framework 4.8；如遇缺少 MSVCP140 等 DLL，请安装微软 Visual C++ 2015–2022 x64 运行库。无需 CUDA。新安装使用空白个人档案。

## 第一次使用

- 右键角色打开圆环菜单。在「外观」选择角色和同屏模式，在「互动」查看陪伴中心、审核问答和编辑触摸区域。
- 桌宠下方「语料」编辑本角色的固定回答。「房间」进入季节小屋。「语音」开始本地听写，快捷键和自动发送可在声音设置中查看。
- 「行为」允许导入透明 PNG 动作图集，点问号查看尺寸和帧要求。仓库根目录提供三份转身示例。
- 通过设置中的退出命令关闭桌宠。请先退出再进行备份或迁移。

## 学习与审核

聊天中用“应该回答：山间落雪”纠正上一问，或打开 **互动 → 学习与审核 → 新增问答**。核对后点「审核通过并生效」。原句立即可用。不同角色的问答、记忆和模型分开保存。

![训练与效果示例，使用演示数据](docs/训练中心44.png)

「训练与效果」支持一键训练、试问、回滚和空闲训练，默认空闲 5 分钟后检查有变化的角色。自研 NumPy Transformer 用审核问答做分类，按匹配结果选择已有回答。它不会逐字生成新回答。清洗后超过 32 字的问题仍能使用原句匹配。

独立测试题示例为 `请问松果星球的暗号是什么 | 山间落雪`。测试问题要换个问法，预期答案保持一致。冲突时可在页面修改测试题或仅本次跳过冲突题。未接管表示交还原聊天流程。详见[本地学习说明](小芽4.4学习说明.md)。

## 隐私与数据

默认关闭在线大模型。启用 API 或在线语音后，请先核对服务商、发送内容和费用。窗口感知可以使用前台窗口标题；文档内容读取默认关闭。语音输入需要麦克风权限。

个人配置、聊天历史、审核库和模型保存在运行目录。备份时先退出，再复制整个个人运行目录，妥善保管其中的 API 密钥。迁移同版本时可复制 `config.json`、`chat_history.json`、`陪伴记忆.sqlite3`、语料编辑文件与自定义资源到新安装目录，不要覆盖想保留的新档案。卸载时先备份，再删除对应版本目录与桌面快捷方式。

## 开发与构建

| 文件 | 用途 |
| --- | --- |
| oc.py、ring.py、studio.py | 应用入口、圆环菜单和帮助 |
| frames40.py、seated41.py、room.py | 角色动画和房间 |
| brain.py、corpus.py、mind42/ | 语料、记忆、决策和训练界面 |
| transformer.py、mind42/net44.py | 自注意力、反向传播、问答训练和验证 |
| listen43.py、neural.py | 离线识别、语音合成 |
| Scene*.cs、Listen40.cs、Setup.cs | Windows 辅助程序和安装器 |

使用全新检出的源码目录和 Windows x64 Python 3.13。在 PowerShell 中执行以下命令。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\compile.ps1
.\.venv\Scripts\python.exe oc.py
.\.venv\Scripts\python.exe -m unittest test_v44
```

源码可直接开发桌宠和训练模块。语音模型体积大，随 Release 安装包提供。若要启用离线语音或重新打包，在干净的源码目录中执行以下命令。请使用尚不存在的 runtime-source 目录。

```powershell
$setup = ".\XiaoYaStudio-4.4.1-win64.exe"
Start-Process $setup -ArgumentList '--extract runtime-source' -Wait
Copy-Item runtime-source\sense43,runtime-source\kokoro-int8-multi-lang-v1_1,runtime-source\vits-icefall-zh-aishell3 . -Recurse -Force
.\.venv\Scripts\python.exe package.py runtime-source
```

构建产物在 build 目录。打包前仅使用干净检出的源码，避免包含个人图片。离线回归用的私人录音不随仓库提供。

## 第三方组件

Python、PyQt5/Qt、NumPy、SciPy、Pillow、pywin32、sherpa-onnx 及其他依赖见 requirements.txt 和包内许可证。离线语音使用 [SenseVoice](https://github.com/FunAudioLLM/SenseVoice)、[Silero VAD](https://github.com/snakers4/silero-vad)、[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) 和 AISHELL-3 VITS。第三方代码、语音模型和资源各自适用原许可。再次分发或商业使用前请核对相应条款。
