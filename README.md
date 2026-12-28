# 单店周排班系统

面向单门店的周排班工具：维护员工与班次模板，安排每周班表，查看班次覆盖情况，并可发布给员工查看。

## 技术栈

- 后端：Python、FastAPI、SQLAlchemy、Alembic、MySQL 8.4
- 前端：Vue 3、Vite、TypeScript、Vitest
- 端到端测试：Playwright
- 部署：Docker Compose

## 目录结构

```
backend/        FastAPI 服务、排班领域逻辑、数据库迁移与测试
frontend/       管理端与员工端前端
e2e/            Playwright 端到端测试
mysql-init/     数据库初始化
scripts/        启动、备份、恢复与验证脚本
docker-compose.yml
```

## 本地运行

1. 安装 Docker Desktop。
2. 从模板创建环境变量文件，并按需修改端口、数据库密码与 `SECRET_KEY`：

   ```powershell
   Copy-Item .env.example .env
   ```

3. 构建并启动数据库、后端与前端：

   ```powershell
   docker compose up -d --build db backend frontend
   ```

4. 访问 <http://localhost:8080/>。

> 环境变量模板与 Compose 文件中的默认密码仅用于本地开发，请在正式部署前替换。

## 测试与验证

- 容器内完整验证：`powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1`
- 后端测试：`docker compose run --rm backend pytest -q`
- 前端单元测试：`npm --prefix frontend run test:unit -- --run`
- 端到端测试：`powershell -ExecutionPolicy Bypass -File .\scripts\run-e2e.ps1`