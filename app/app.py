#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Artisan API
Flask application for orchestrating AI-driven code generation workflows.
"""

import os
import sys
import time
import logging
import traceback
from pathlib import Path

from flask import Flask, request, jsonify
from flask_restful import Api, Resource
from flask_cors import CORS


# --- Setup -------------------------------------------------------------------

ARTISAN_PATH = os.getenv("ARTISAN_APP_PATH", "/deploy/src")
sys.path.insert(0, ARTISAN_PATH)

app = Flask("artisan-api")
api = Api(app)
CORS(app)

# Logging
app.logger.addHandler(logging.StreamHandler(sys.stdout))
app.logger.setLevel(logging.INFO)


# --- Helpers -----------------------------------------------------------------

def list_available_categories(base_path: Path) -> dict:
    """Discover categories and workflows under artisan path."""
    categories = {}
    if not base_path.exists():
        return categories

    for category_dir in base_path.iterdir():
        if not category_dir.is_dir() or category_dir.name.startswith("_"):
            continue

        workflows = [
            wf.name for wf in category_dir.iterdir()
            if wf.is_dir() and wf.name.startswith("workflow_")
        ]

        if workflows:
            categories[category_dir.name] = {
                "workflows": sorted(workflows),
                "description": f"{category_dir.name.title()} application generation"
            }

    return categories


def import_workflow(category: str, workflow: str):
    """Dynamically import and return the workflow's kickoff function."""
    try:
        module_path = f"categories.{category}.{workflow}.main"
        module = __import__(module_path, fromlist=["kickoff"])
        return getattr(module, "kickoff")
    except ImportError as e:
        raise RuntimeError(f"Workflow not found: {category}/{workflow}") from e
    except AttributeError as e:
        raise RuntimeError("Workflow module missing 'kickoff' function") from e


# --- Resources ---------------------------------------------------------------

class Health(Resource):
    def get(self):
        return {"status": "ok", "service": "artisan-api", "version": "1.0.0"}, 200


class ExecuteWorkflow(Resource):
    """Execute a workflow based on category and use case."""

    def post(self):
        start_time = time.time()
        try:
            data = request.get_json(force=True)
            app.logger.info(f"Received request: {data}")

            error = self._validate_payload(data)
            if error:
                return error, 400

            use_case = data["use_case"]
            category = data.get("category", "web")
            workflow = data.get("workflow", "workflow_1")
            session_id = data.get("session_id")

            app.logger.info(f"Running workflow: {category}/{workflow}")

            workflow_result = self._run_workflow(category, workflow, use_case, session_id)

            # Extract artifacts
            system_keys = {"completed", "session_id", "output_path", "use_case"}
            artifacts = {k: v for k, v in workflow_result.items() if k not in system_keys and v is not None}

            metadata = {
                "category": category,
                "workflow": workflow,
                "artifact_types": list(artifacts.keys()),
                "artifact_count": len(artifacts),
            }

            if "erd_model" in artifacts and isinstance(artifacts["erd_model"], dict):
                metadata["entities_count"] = len(artifacts["erd_model"].get("entities", []))

            response = {
                "success": workflow_result.get("completed", False),
                "session_id": workflow_result.get("session_id", ""),
                "artifacts": artifacts,
                "output_path": workflow_result.get("output_path", ""),
                "metadata": metadata,
                "performance": round(time.time() - start_time, 3),
                "error": False,
            }

            app.logger.info(f"Workflow completed: {response['session_id']}")
            return response, 200

        except Exception as e:
            app.logger.error(f"Workflow execution failed: {e}")
            app.logger.debug(traceback.format_exc())

            return {
                "success": False,
                "message": str(e),
                "performance": round(time.time() - start_time, 3),
                "error": True,
            }, 500

    # --- Internal Methods -----------------------------------------------------

    @staticmethod
    def _validate_payload(data: dict):
        if not data:
            return {"message": "Request body is required", "error": True}
        if not data.get("use_case"):
            return {"message": "Missing required field: use_case", "error": True}
        return None

    @staticmethod
    def _run_workflow(category: str, workflow: str, use_case: str, session_id: str = None):
        """Run the given workflow dynamically."""
        kickoff = import_workflow(category, workflow)
        state = kickoff(use_case=use_case, session_id=session_id)

        output_path = f"/outputs/{category}/{workflow}/{state.session_id}"
        result = {
            "completed": getattr(state, "completed", False),
            "session_id": getattr(state, "session_id", session_id),
            "output_path": output_path,
        }

        # Merge other state attributes
        if hasattr(state, "__dict__"):
            result.update({k: v for k, v in state.__dict__.items() if not k.startswith("_")})
        elif hasattr(state, "dict"):  # Pydantic model
            result.update(state.dict())

        return result


class Categories(Resource):
    """List available categories and their workflows."""

    def get(self):
        try:
            artisan_root = Path(ARTISAN_PATH) / "categories"
            categories = list_available_categories(artisan_root)
            return {"categories": categories, "total": len(categories)}, 200
        except Exception as e:
            app.logger.error(f"Failed to list categories: {e}")
            return {"message": "Failed to list categories", "error": str(e)}, 500


# --- Routes ------------------------------------------------------------------

api.add_resource(Health, "/health")
api.add_resource(ExecuteWorkflow, "/api/v1/execute")
api.add_resource(Categories, "/api/v1/categories")


@app.route("/")
def root():
    return jsonify({
        "service": "Artisan API",
        "version": "1.0.0",
        "description": "AI Agent Workflow Orchestration API",
        "endpoints": {
            "health": "/health",
            "execute": "/api/v1/execute",
            "categories": "/api/v1/categories",
        },
    })


if __name__ == "__main__":
    port = int(os.getenv("ARTISAN_PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=False)