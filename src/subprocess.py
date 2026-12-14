import asyncio

from .models import CommandResult


async def run_command_for_file(
    command_template: list[str],
    file_path: str,
    timeout_seconds: float,
) -> CommandResult:
    command = [argument.replace("{file}", file_path) for argument in command_template]
    process = await asyncio.create_subprocess_exec(
        *command,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    timed_out = False
    try:
        await asyncio.wait_for(process.wait(), timeout=timeout_seconds)
    except asyncio.TimeoutError:
        timed_out = True
        process.kill()
        await process.wait()

    return CommandResult(
        file_path=file_path,
        exit_code=process.returncode,
        timed_out=timed_out,
    )


async def run_commands_for_files(
    command_template: list[str] | None,
    file_paths: list[str],
    timeout_seconds: float,
) -> list[CommandResult]:
    if command_template is None:
        return []

    results: list[CommandResult] = []
    for file_path in file_paths:
        results.append(
            await run_command_for_file(
                command_template,
                file_path,
                timeout_seconds,
            )
        )
    return results
