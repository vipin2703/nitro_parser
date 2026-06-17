"""
Stack-based algorithm: flat structural items list ko nested parent-child
(heading -> children) document tree mein convert karta hai.
"""


def build_nested_tree(flat_items):
    """Flat list of structural items ko ek nested tree mein compile karta hai."""
    root = {"type": "DocumentRoot", "children": []}

    # Hierarchy track karne ke liye dictionary-based stack (numeric-type bugs se bachne ke liye).
    stack = [{"level": -1, "node": root}]

    for item in flat_items:
        current_level = item["level"] if item["level"] is not None else 999

        node = {
            "type": item["type"],
            "level": item["level"],
            "page_no": item["page_no"],
            "confidence_score": item.get("confidence_score", 1.0),
            "text": item.get("text", ""),
        }

        if item["type"] == "Heading":
            node["children"] = []

            while len(stack) > 1 and stack[-1]["level"] >= current_level:
                stack.pop()

            parent_node = stack[-1]["node"]
            parent_node.setdefault("children", []).append(node)
            stack.append({"level": current_level, "node": node})
        else:
            parent_node = stack[-1]["node"]
            parent_node.setdefault("children", []).append(node)

    return root["children"]
