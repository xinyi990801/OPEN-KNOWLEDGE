# 乡建 DAO（xjdao）接入说明

上游文档：<https://github.com/xjdao2025/integration>（xjdao OAuth 登录、直接发帖、积分支付、Faucet 发放）。
本仓库已实现**登录 + 发帖**两项，支付与发放保留接入位。

## 1. 已实现：接到哪里

| 能力 | 代码位置 | 用户入口 |
| --- | --- | --- |
| xjdao 登录（授权码 + PKCE S256） | `opengrow/xjdao.py`、`opengrow/dao_views.py::start/callback` | `/auth/xjdao/start`、`/auth/xjdao/callback` |
| 外部身份映射（Rice `sub`） | `models.XjdaoIdentity`（issuer+sub 唯一） | 个人页显示 handle |
| 发帖到社区广场 | `dao_views.share`、`xjdao.publish_post` | 协议详情页「分享到乡建 DAO」`/dao/share/<protocol>/v<n>/` |
| 幂等与结果保存 | `models.XjdaoPost`（Idempotency-Key 唯一，保存 uri/cid/post_url） | 分享页「最近分享」、`/dao/posts/` |

未实现（保留接入位）：
- 稻米积分支付：对应现有交易模块（`shop_views.py`、订单模型）。需要 `RICE_PAYMENT_KEY`、`RICE_POINT_ID`、`RICE_PAYEE_ACCOUNT_ID`、`MERCHANT_RETURN_URL`。
- Faucet 定额发放：对应新用户/贡献奖励。需要 `DEMO_FAUCET_APP_ID/KEY` 与领取人 Rice 绑定。

## 2. 配置（服务端环境变量）

```dotenv
XJDAO_FRONTEND_ORIGIN=https://xjdao.net
XJDAO_API_ORIGIN=https://xjdao.net
XJDAO_CLIENT_ID=<登记后获得>
XJDAO_CLIENT_SECRET=<登记后获得，仅服务端>
XJDAO_REDIRECT_URI=https://你的域名/auth/xjdao/callback
OPENGROW_PUBLIC_BASE_URL=https://你的域名   # 可选；发帖时生成文章链接
```

- 向 xjdao 管理员登记：应用名称、目标环境、完整 HTTPS 回调（同登记/授权/换码三处一致）、scope `identity profile posts:write`。
- 未配置时：登录/分享页返回 503 并显示配置指引，不报错、不落库。
- 回调地址在本机 `127.0.0.1` 不可登记；演示配置阶段需要 HTTPS 公网地址或反向代理。

## 3. 登录流程

1. `/auth/xjdao/start`：生成 state + PKCE verifier（存 session），跳转 `{FRONTEND}/oauth/authorize`，scope 含 `identity profile posts:write`。
2. 用户同意后回调 `/auth/xjdao/callback?code&state`：校验 state、有效期、一次性；服务端 `POST {API}/api/oauth/token`（授权码 60 秒有效）。
3. `GET {API}/api/oauth/userinfo` 取 `sub`（稳定 Rice 用户 ID）与 `handle`。
4. 按 `(XJDAO_API_ORIGIN, sub)` 查找/创建 `XjdaoIdentity`；未登录则创建本地账号 `xjdao_<sub>`；建立 Django 会话。
5. 访问令牌有效期 900 秒，过期后分享页会引导重新授权。

## 4. 发帖流程

1. 协议详情页点「分享到乡建 DAO」→ `/dao/share/<protocol>/v<n>/`。
2. 生成幂等键 UUID 并先落 `XjdaoPost(pending)`，再 `POST {API}/v1/posts`（Bearer + Idempotency-Key）。
3. 成功保存 `uri/cid/post_url`；401 提示重新授权；失败保存错误并展示。
4. 相同操作重试沿用同一幂等键，不会重复发帖。

## 5. 验收清单

- [ ] 未配置：`/auth/xjdao/start` 返回 503 与配置指引（不崩溃）。
- [ ] 配置后：登录一次、拒绝一次；确认回调 state 校验、重复回调拒绝。
- [ ] 同账号重复登录命中同一 `XjdaoIdentity`。
- [ ] 发帖成功返回 `post_url`，分享页可见；同键重试不重复。
- [ ] 401（令牌过期/缺 posts:write）有明确提示。
- [ ] 日志与页面不出现 client_secret 或 access_token。
