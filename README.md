# Strata for fnOS

将官方 Strata Linux 桌面程序运行在飞牛 NAS，在 NAS 浏览器桌面的 iframe 小窗口中操作原版界面，并提供带 API Key 的模型接口。

开发者：strata。飞牛适配与发布：伯承。此项目为第三方 NAS 适配，与上游 Strata 项目无隶属关系。上游地址：[Niko1221/Strata](https://github.com/Niko1221/Strata)。

## 实现和版本

基于官方 Strata **0.2.29 Linux x86_64**，使用上游发布文件和同版本前端源码的 SHA-256 校验。飞牛安装包原生运行 Node host、Control（内含 Python）和 Harness，界面由原版 React 前端在飞牛 iframe 中呈现。无需 Docker、Python 套件、X11 或 VNC，不会在安装时拉取容器镜像。独立 Docker 部署仍单独保留，与飞牛安装包无关。

保留上游聊天、模型管理、Serving、工具和引擎下载机制。补充 NAS 所需的文件夹授权、网关路径适配、首次使用教程和设置页面。原版浏览器工具所需的 Chromium Headless Shell 及用户态共享库也随包提供，不依赖 NAS 另装浏览器。应用自身通过飞牛应用中心更新；引擎和组件继续使用原版更新机制。Windows 的托盘、开机启动及打开资源管理器等操作需要使用飞牛对应的应用管理和文件管理方式。

显卡检测与推理支持以[上游能力说明](https://github.com/Niko1221/Strata/blob/main/docs/CAPABILITIES.md)为准。NVIDIA、AMD、Intel 均需要 NAS 内核已安装兼容的硬件驱动；应用不会替换 NAS 内核驱动。匹配的引擎由上游机制按需安装。Intel Level Zero / OpenCL 用户态库已私有打包，检测到 Intel 设备时启用；对于需要较新 GNU ABI 的引擎，使用应用私有动态加载器，保留原始引擎文件和签名，不替换 NAS 系统库。安装包不会把不支持的显卡变为受支持。

## 飞牛安装

下载 Releases 中标有“原生版”的 `.fpk`，在应用中心手动安装。需要 fnOS 1.2.1102 或以上及 x86_64 设备。上游当前未提供对应的 ARM Linux 运行环境，本版不宣称支持 ARM。

安装后从飞牛桌面打开 Strata，即在当前 NAS 标签页的小窗口中访问。首次打开点击“打开飞牛授权设置”，授权存放模型的目录并赋予读写权限，保存后应用自动进入。默认使用首个授权目录；其他授权目录可以在模型存储设置中指定。模型下载、相关缓存和已有模型读取均使用授权目录。若系统授权尚未生效，请在应用中心停止后重新启动。

`stratanas-data` 保存工作区、聊天、设置及下载的引擎；模型保存在独立授权目录，不随应用卸载删除。应用不递归修改授权目录权限，也不自动移动或删除已有模型。撤销所有目录授权后会停止模型服务并显示授权提示。原容器版本的 `/models` 符号链接会改为真实授权路径，配置迁移前保留备份。

安装所需的 Node、Python、Control、Harness、前端和工具浏览器已离线打包。安装阶段只校验并展开本地文件，不请求镜像仓库，不运行 pip，不安装或改动系统软件包。首次展开运行环境需要临时空间，模型下载另需相应磁盘、内存和显存。请勿以安装进度 100% 作为模型已下载或能推理的依据。

飞牛桌面通过 `/app/stratanas/` Unix socket 统一网关访问，使用 NAS 登录；不开放额外桌面端口。应用以独立包用户运行，通过 `video` 和 `render` 附加组访问已有 GPU 设备。

首次使用提供截图轮播教程，可跳过、完成或关闭，之后不会每次弹出；设置中可重新查看。赞赏完全自愿，不影响功能，位于“设置 → 赞赏支持”。教程图片和二维码随包离线提供。

## 模型下载加速源

飞牛版在模型下载页展开「模型下载加速源」，选择 HF-Mirror 并保存，或输入兼容 Hugging Face 的 HTTPS 根地址并点击「添加并选用」。最多保存 12 个自定义地址。等待当前任务结束后，在飞牛应用中心停止并重新启动 Strata。再次展开面板可查看当前生效地址。选择「使用 Strata 原下载源设置」并保存、重启即可还原。

镜像仅用于支持 HF_ENDPOINT 的公开模型下载。只添加信任的镜像，镜像可获知请求的模型和文件名。引擎、应用更新及独立 ModelScope 链接不经过该地址。镜像速度和可用性取决于网络及站点。

## 飞牛侧栏轮播

Strata 从腾讯微云公开笔记「飞牛应用广告」读取配置。将下面一行填到笔记的 Strata 段，替换示例地址。最多两项，图片使用 HTTPS，点击地址可省略。应用约每五分钟刷新一次。

```text
Strata: [{"image":"https://example.com/banner.jpg","href":"https://example.com/","alt":"广告图片"},{"image":"https://example.com/banner2.jpg","alt":"第二张广告图片"}]
```

将应用名后留空，或填 `none`，即可恢复随包的 Radiance 与 Basalt 介绍图。介绍图不可点击。微云超时、格式错误或广告图片加载失败时保留内置展示。

升级请在飞牛应用中心覆盖安装。应用标识、数据共享目录、授权模型路径及浏览器入口沿用上一版。

## NAS API

首次启动保持原版 Strata 默认设置。与 Windows 桌面版一样，在 **Serving** 页面生成 API Key 并开启局域网共享，再在其他设备使用；没有擅自打开 API。默认 API 端口为 **8787**，端口冲突时自动选择空闲端口，以 Serving 页面显示的地址为准。

```sh
curl http://NAS-IP:8787/v1/models \
  -H 'Authorization: Bearer YOUR_API_KEY'
```

OpenAI 客户端 Base URL：`http://NAS-IP:8787/v1`。支持 `POST /v1/chat/completions`、`POST /v1/responses` 和 Anthropic `POST /v1/messages`，具体模型能力由上游决定。未加载模型时列表为空，不能据此宣称推理已经测试通过。

API 端口只提供带密钥的推理接口。管理 host 仅监听动态分配的回环端口，经 Unix socket 供飞牛网关访问。

## 普通 Docker 部署

```sh
cp .env.example .env
docker compose up -d
```

在 `http://NAS-IP:8790/app/stratanas/` 访问桌面。用户名 `strata`，随机密码保存在应用自己的 `data/access.txt`。可由管理员使用 `docker exec strata-fnos cat /data/access.txt` 在本机查看；不要把该文件上传到 GitHub。

NVIDIA 使用 `docker compose -f docker-compose.yml -f docker-compose.nvidia.yml up -d`。AMD 使用 `docker-compose.amd.yml`，Intel/其他 DRI 设备使用 `docker-compose.dri.yml`；DRI 设备组号按宿主实际情况设置。

模型默认放在宿主的 `./models`，可在 `.env` 中把 `STRATA_MODEL_PATH` 改为已有模型库的绝对路径，确保 `PUID` / `PGID` 对它可读写。模型目录与聊天和引擎数据分开挂载。新建且为空的 root 所有模型目录仅初始化目录自身的用户身份；已有文件和飞牛授权目录不做所有者变更。模型目录不可写时会显示修复提示，并阻止启动和模型下载。

更改 `.env` 中 `STRATA_API_PORT` 可以调整 API 端口。`STRATA_UI_PORT` 调整独立桌面网页端口；设置为 `0` 可关闭它，只保留 Unix socket 网关。

## 构建和验证

Linux 构建：

```sh
python3 scripts/build_native_runtime.py
python3 scripts/build_fpk.py --fnpack PATH_TO_FNPACK
```

`native-runtime.tar.gz` 保留 Linux 可执行权限，支持在 Windows 本地使用 fnpack 打包签名。签名传入 `--key` 和 `--cert`，私钥不得提交仓库或 CI。`native.yml` 在 Linux 非 root 用户下验证原生生命周期、授权与撤销、真实 host、原版 API 密钥校验、重启持久化、真实 Harness 的聊天与工具执行路径，以及原版浏览器工具和桌面/手机界面。模型回复使用测试工作端验证通信流程，不代表真实显卡推理质量；真实 fnOS 安装与显卡推理仍需实机验证。

独立 Docker 镜像通过手动触发 `release.yml` 构建，不参与原生 FPK 的安装或启动。

Strata 使用 MIT 许可证，保留于 `LICENSE.upstream`。模型和第三方组件遵循各自许可证。

## 同版本前端源码

`vendor/strata-host-0.2.29.tar.gz` 来自上游 v0.2.29，提交 `3f72fa282604d2405e00a73c928c5076bc0c0df0` 的 `app/host`，保留 MIT 许可。`upstream.lock.json` 记录归档校验值，`scripts/prepare_ui.py` 仅向设置页增加本发行的教程和赞赏页面。应用版本号与原版一致为 **0.2.29**。

原生版同时纳入上游主分支 `7db50583baa0cb355bcb156cd51651260c771546` 的 host 修复和官方签名更新源中的 Control **0.1.78**。`upstream.lock.json` 记录源码、Control 和 ABI 验证用官方引擎的 SHA-256；更新源已使用上游内置 Ed25519 公钥核验。应用本体版本仍为 **0.2.29**。

飞牛安装包修订号为 **0.2.29-1**，用于商店识别本次原生更新；Strata 本体仍为 **0.2.29**。
