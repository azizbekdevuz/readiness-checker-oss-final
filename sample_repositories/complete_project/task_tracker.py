def format_task(task, completed=False):
    return f"[{'x' if completed else ' '}] {task}"
