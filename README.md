# Strata for fnOS

将官方 Strata Linux 桌面程序运行在飞牛 NAS，在 NAS 浏览器桌面的 iframe 小窗口中操作原版界面，并提供带 API Key 的模型接口。

开发者：strata。飞牛适配与发布：伯承。此项目为第三方 NAS 适配，与上游 Strata 项目无隶属关系。上游地址：[Niko1221/Strata](https://github.com/Niko1221/Strata)。

## 实现和版本

基于官方 Strata **0.2.29 Linux x86_64 AppImage**。Docker 构建时下载官方文件，使用 `upstream.lock.json` 中的 SHA-256 校验。保留官方桌面程序、Node host、Control、推理引擎安装机制及 API；使用同版本源码重新构建前端，仅在设置中添加使用教程和赞赏支持页面；桌面会话由 Xvfb、x11vnc、noVNC 承载。

聊天、模型管理、设置、Serving 和文件选择都在原版桌面程序中运行。文件选择器看到的模型库是用户授权目录对应的 `/models` 和 `/authorized/`，工作区为 `/data/workspace`。NVIDIA 的 CUDA 运行库、AMD 的 HIP 运行库、Intel 的 oneAPI 运行库随上游选定的引擎下载。自动识别覆盖上游支持的 Linux 显卡，不声称支持上游尚不支持的每一张卡。

模型和硬件支持以[上游能力说明](https://github.com/Niko1221/Strata/blob/main/docs/CAPABILITIES.md)为准，容器不能让不支持的显卡或模型变为受支持。

## 飞牛安装

从本仓库 Releases 下载 `.fpk`，在应用中心手动安装。需要 fnOS 1.2.1102 或以上、Docker、Python 3.12、x86_64 设备。ARM 不在此版范围内，上游目前未提供 ARM Linux 桌面安装包。

应用中心一键安装，不额外要求选择显卡或填写端口。自动检测识别 NVIDIA、AMD `/dev/kfd`、其他 `/dev/dri` 设备；Intel 用户态 compute / Level Zero 依赖按检测结果自动下载到容器。NVIDIA 需要 NAS 已正确配置 NVIDIA Container Toolkit；AMD/Intel 仍需对应的上游驱动运行环境。安装后从飞牛桌面打开 Strata，即在当前 NAS 标签页的小窗口内运行。

首次打开时点击“授权模型文件夹”，在飞牛应用设置中授权可读写的目录并保存。应用只将系统下发的 `TRIM_DATA_ACCESSIBLE_PATHS` 挂载为模型库，不映射其他 NAS 目录。第一个授权目录作为默认模型库，其他授权目录可在原版文件选择器中浏览。更改或撤销授权后保存设置，应用将重新创建容器以更新挂载；若平台提示需要重启，请在应用中心停止后重新启动。

`stratanas-data` 共享目录保存工作区、聊天、设置及下载的引擎；模型保存在用户授权的独立目录，不随应用卸载删除。应用不递归修改授权目录的所有者和权限，不自动移动或删除已有模型。首次拉取容器和展开桌面程序需要额外磁盘空间，下载大模型前请按上游要求检查内存、显存和磁盘。

飞牛桌面通过 `/app/stratanas/` 统一网关访问，使用系统 NAS 登录；不开放独立的桌面网页端口。容器主要进程以非 root 用户运行。

首次打开提供带真实截图的轮播使用教程，可逐步查看、跳过或关闭；在“设置 → 使用教程”中随时重新查看。赞赏位于“设置 → 赞赏支持”，完全自愿。教程图片和二维码随镜像离线提供。

## NAS API

首次启动保持原版 Strata 默认设置。与 Windows 桌面版一样，在 **Serving** 页面生成 API Key 并开启局域网共享，再在其他设备使用；没有擅自打开 API。默认 API 端口为 **8787**，端口冲突时自动选择空闲端口，以 Serving 页面显示的地址为准。

```sh
curl http://NAS-IP:8787/v1/models \
  -H 'Authorization: Bearer YOUR_API_KEY'
```

OpenAI 客户端 Base URL：`http://NAS-IP:8787/v1`。支持 `POST /v1/chat/completions`、`POST /v1/responses` 和 Anthropic `POST /v1/messages`，具体模型能力由上游决定。未加载模型时列表为空，不能据此宣称推理已经测试通过。

API 端口只提供推理接口，不提供桌面管理接口。不要把桌面本地 host 端口、VNC 端口或 websocket 端口映射到公网。内部默认占用 47831、5907、6087，安装时 API 端口不能与它们相同。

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

```sh
docker build -t strata-fnos .
python scripts/build_fpk.py --fnpack PATH_TO_FNPACK
```

签名需要在本机传入 `--key` 与 `--cert`，私钥不得提交仓库。GitHub Actions 验证真实官方桌面程序的 host 启动、网关页面、VNC websocket 握手、API Key 拒绝/接受与重启持久化，并保存桌面截图和日志。GPU 推理性能、真实 NAS 安装和全部桌面功能需要对应设备实测，不用无 GPU CI 的结果替代。

Strata 使用 MIT 许可证，保留于 `LICENSE.upstream`。模型和第三方组件遵循各自许可证。

## 同版本前端源码

`vendor/strata-host-0.2.29.tar.gz` 来自上游 v0.2.29，提交 `3f72fa282604d2405e00a73c928c5076bc0c0df0` 的 `app/host`，保留 MIT 许可。`upstream.lock.json` 记录归档校验值，`scripts/prepare_ui.py` 仅向设置页增加本发行的教程和赞赏页面。应用版本号与原版一致为 **0.2.29**。
