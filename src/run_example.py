#!/usr/bin/env python
"""Runner script for category workflows."""

import argparse
import sys
from pathlib import Path

# Add server to path
sys.path.insert(0, str(Path(__file__).parent))


def run_web_workflow():
    """Run the web workflow example."""
    from categories.web.workflow_1.main import kickoff
    
    # Simple use case to minimize API costs
    use_case = """
Build a simple blog platform:
- Users with name and email
- Posts with title and content
- Each post belongs to a user
    """.strip()
    
    print("Starting web code generation workflow...")
    print("=" * 70)
    print(f"Use case:\n{use_case}\n")
    print("=" * 70)
    
    try:
        result = kickoff(use_case)
        
        if result.completed:
            print(f"\n✅ SUCCESS! Session: {result.session_id}")
            
            if result.erd_model:
                entities = result.erd_model.get('entities', [])
                print(f"\nEntities extracted: {len(entities)}")
                for entity in entities:
                    attrs = entity.get('attributes', [])
                    print(f"  - {entity.get('name')}: {len(attrs)} attributes")
            
            print(f"\n📁 Output files created in:")
            print(f"   categories/web/workflow_1/outputs/{result.session_id}/")
            
            return 0
        else:
            print("\n❌ Workflow failed - check logs above")
            return 1
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
        return 130
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run category workflows")
    parser.add_argument(
        "--category",
        default="web",
        help="Category to run (default: web)"
    )
    
    args = parser.parse_args()
    
    if args.category == "web":
        sys.exit(run_web_workflow())
    else:
        print(f"❌ Unknown category: {args.category}")
        sys.exit(1)
