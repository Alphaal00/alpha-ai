import hmac
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

mcp = FastMCP("ALPHA AI Cloudflare Gateway")
CF_API = "https://api.cloudflare.com/client/v4"


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Required Railway variable is missing: {name}")
    return value


async def cf_request(method: str, path: str, payload: dict | None = None) -> Any:
    token = required_env("CLOUDFLARE_API_TOKEN")
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.request(
            method,
            CF_API + path,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
    if not data.get("success", False):
        errors = data.get("errors", [])
        raise RuntimeError(f"Cloudflare API rejected the request: {errors}")
    return data.get("result")


@mcp.tool()
async def cloudflare_account_info() -> dict:
    """Read the Cloudflare account identity associated with the configured API token."""
    result = await cf_request("GET", "/accounts")
    return {"accounts": result}


@mcp.tool()
async def cloudflare_list_zones() -> dict:
    """List Cloudflare zones (domains) accessible to the configured token."""
    result = await cf_request("GET", "/zones?per_page=50")
    return {"zones": result}


@mcp.tool()
async def cloudflare_list_dns_records(zone_id: str, name: str | None = None) -> dict:
    """List DNS records in a zone; optionally filter by exact DNS record name."""
    query = "?per_page=100"
    if name:
        query += "&name=" + httpx.QueryParams({"name": name})["name"]
    result = await cf_request("GET", f"/zones/{zone_id}/dns_records{query}")
    return {"records": result}


@mcp.tool()
async def cloudflare_create_dns_record(
    zone_id: str, record_type: str, name: str, content: str,
    ttl: int = 1, proxied: bool = False
) -> dict:
    """Create one DNS record after the caller has confirmed the exact record values."""
    payload = {"type": record_type, "name": name, "content": content, "ttl": ttl, "proxied": proxied}
    result = await cf_request("POST", f"/zones/{zone_id}/dns_records", payload)
    return {"created_record": result}


@mcp.tool()
async def cloudflare_update_dns_record(
    zone_id: str, record_id: str, record_type: str, name: str, content: str,
    ttl: int = 1, proxied: bool = False
) -> dict:
    """Update an existing DNS record using its exact zone and record IDs."""
    payload = {"type": record_type, "name": name, "content": content, "ttl": ttl, "proxied": proxied}
    result = await cf_request("PUT", f"/zones/{zone_id}/dns_records/{record_id}", payload)
    return {"updated_record": result}


@mcp.tool()
async def cloudflare_delete_dns_record(zone_id: str, record_id: str) -> dict:
    """Delete one DNS record by exact zone and record IDs."""
    result = await cf_request("DELETE", f"/zones/{zone_id}/dns_records/{record_id}")
    return {"deleted_record": result}


@mcp.tool()
async def cloudflare_list_pages_projects(account_id: str) -> dict:
    """List Cloudflare Pages projects for the specified account."""
    result = await cf_request("GET", f"/accounts/{account_id}/pages/projects")
    return {"projects": result}


@mcp.tool()
async def cloudflare_list_pages_deployments(account_id: str, project_name: str) -> dict:
    """List deployments for a Cloudflare Pages project."""
    result = await cf_request("GET", f"/accounts/{account_id}/pages/projects/{project_name}/deployments")
    return {"deployments": result}


async def health(_: Request) -> JSONResponse:
    return JSONResponse({"service": "ALPHA AI Cloudflare Gateway", "status": "online"})


class BearerGuard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path") != "/health":
            expected = os.getenv("MCP_ACCESS_TOKEN", "").strip()
            headers = dict(scope.get("headers", []))
            supplied = headers.get(b"authorization", b"").decode("latin1")
            if not expected or not hmac.compare_digest(supplied, f"Bearer {expected}"):
                response = JSONResponse({"error": "Unauthorized"}, status_code=401)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


app = mcp.streamable_http_app()
app.routes.append(Route("/health", health, methods=["GET"]))
app = BearerGuard(app)
