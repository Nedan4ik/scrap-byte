from __future__ import annotations
import ast
from contextlib import redirect_stderr, redirect_stdout
import io
import math
import random
import threading
import time
import traceback
import sys
from typing import Any
from coding.ExecutionResult import ExecutionResult


class Interpretator:
    FEATURE_NODES = {
        "if": (ast.If, ast.IfExp),
        "for": (ast.For, ast.AsyncFor),
        "while": (ast.While,),
        "def": (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda),
        "function": (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda),
        "class": (ast.ClassDef,),
        "import": (ast.Import, ast.ImportFrom),
        "try": (ast.Try, ast.ExceptHandler, getattr(ast, "TryStar", ast.Try)),
        "except": (ast.ExceptHandler,),
        "comprehension": (ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp),
    }

    LEVEL_BANS = {
        1: ["if", "for", "while", "def", "class", "import", "try", "except", "comprehension"],
        2: ["while", "def", "class", "import", "try", "except", "comprehension"],
        3: ["while", "def", "class", "import", "try", "except", "comprehension"],
        4: ["class", "import", "try", "except"],
        5: ["import"],
    }

    LEVEL_FUNCTION_BANS = {
        3: ["pos", "bin_pos", "trash_pos", "nearest_trash"],
    }

    ALL_DRONE_COMMANDS = {
        "forward", "turn_left", "turn_right", "turn_to", "left", "right", "pickup", "drop", "unload",
        "activate", "hack",
        "pos", "get_pos", "heading", "heading_name", "angle", "front",
        "is_air", "is_obstacle", "is_moving", "is_turning", "is_busy",
        "can_forward", "front_is_obstacle", "front_is_air", "can_pickup", "has_trash",
        "is_carrying", "has_cargo", "can_drop", "at_bin", "bin_pos", "trash_pos", "nearest_trash",
        "can_activate", "at_terminal", "terminal_pos", "gates_open",
        "sleep", "wait", "wait_idle",
    }

    LEVEL_ALLOWED_COMMANDS = {
        1: {"forward", "turn_left", "turn_right", "left", "right", "pickup"},
        2: {
            "forward", "turn_left", "turn_right", "left", "right", "pickup",
            "can_forward", "front_is_obstacle", "front_is_air", "can_pickup", "has_trash",
            "is_obstacle", "is_air", "front", "pos", "get_pos", "heading", "heading_name",
        },
    }

    def __init__(self, context: dict | None = None, level_index: int | None = 1):
        self.game = None
        self.level = None
        self.drone = None
        self.level_index = level_index
        self.env: dict[str, Any] = {}
        self.output_history: list[str] = []
        self.disallowed_features: set[str] = set()
        self.disallowed_functions: set[str] = set()
        self.allowed_drone_commands: set[str] | None = None
        self._thread: threading.Thread | None = None
        self._stop_requested = False
        self.action_delay: float = 0.7
        self.check_delay: float = 0.1
        self.steps_count: int = 0
        self.current_line: int | None = None
        self.current_span: tuple[int, int, int] | None = None
        self.on_line_step: Any = None
        self.on_call_step: Any = None

        if level_index is not None:
            self.set_level_restrictions(level_index)
        self.set_context(**(context or {}))

    @property
    def globals(self) -> dict[str, Any]:
        return self.env

    @property
    def locals(self) -> dict[str, Any]:
        return self.env

    def disallow_feature(self, feature: str):
        self.disallowed_features.add(feature.lower())

    def allow_feature(self, feature: str):
        self.disallowed_features.discard(feature.lower())

    def disallow_function(self, name: str):
        self.disallowed_functions.add(name)

    def allow_function(self, name: str):
        self.disallowed_functions.discard(name)

    def set_disallowed_features(self, features: list[str] | set[str]):
        self.disallowed_features = {f.lower() for f in features}

    def set_disallowed_functions(self, functions: list[str] | set[str]):
        self.disallowed_functions = set(functions)

    def allow_all(self):
        self.level_index = None
        self.disallowed_features.clear()
        self.disallowed_functions.clear()
        self.allowed_drone_commands = None

    def set_level_restrictions(self, level: int):
        self.level_index = level
        self.set_disallowed_features(self.LEVEL_BANS.get(level, []))
        self.set_disallowed_functions(self.LEVEL_FUNCTION_BANS.get(level, []))
        if level in self.LEVEL_ALLOWED_COMMANDS:
            self.allowed_drone_commands = set(self.LEVEL_ALLOWED_COMMANDS[level])
        else:
            self.allowed_drone_commands = None

    def validate_code(self, code: str) -> tuple[bool, str | None]:
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return False, f"Синтаксическая ошибка: {e}"

        for node in ast.walk(tree):
            for feat in self.disallowed_features:
                if isinstance(node, self.FEATURE_NODES.get(feat, ())):
                    line = getattr(node, "lineno", "?")
                    return False, f"Использование {feat} запрещено на этом уровне (строка {line})"

            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
                if not name:
                    continue
                line = getattr(node, "lineno", "?")
                if self.disallowed_functions and name in self.disallowed_functions:
                    return False, f"Использование функции '{name}()' запрещено на этом уровне (строка {line})"
                if self.allowed_drone_commands is not None and name in self.ALL_DRONE_COMMANDS:
                    if name not in self.allowed_drone_commands:
                        return False, f"Команда '{name}()' недоступна на {self.level_index} уровне (строка {line}). Разрешены только: forward(), turn_left(), turn_right(), pickup()"

        return True, None

    def set_context(self, game=None, level=None, drone=None, **kwargs):
        if game is not None:
            self.game = game
        if level is not None:
            self.level = level
        self.drone = drone or (self.level.drone if self.level and hasattr(self.level, "drone") else self.drone)
        self._rebuild_environment(**kwargs)

    def _is_busy(self) -> bool:
        return bool(self.drone and (getattr(self.drone, "is_busy", False) or getattr(self.drone, "is_moving", False) or getattr(self.drone, "is_turning", False)))

    def _front_tile(self) -> tuple[int, int, bool]:
        if not self.drone or not self.level:
            return -1, -1, True
        dc, dr = self.drone.DIR_OFFSETS[self.drone.heading]
        fc, fr = self.drone.col + dc, self.drone.row + dr
        return fc, fr, self.level.is_air(fc, fr)

    def _front_is_obstacle(self) -> bool:
        if not self.drone or not self.level:
            return False
        dc, dr = self.drone.DIR_OFFSETS[self.drone.heading]
        fc, fr = self.drone.col + dc, self.drone.row + dr
        return bool(getattr(self.level, "is_obstacle", lambda c, r: False)(fc, fr))

    def _front_is_air(self) -> bool:
        if not self.drone or not self.level:
            return True
        dc, dr = self.drone.DIR_OFFSETS[self.drone.heading]
        fc, fr = self.drone.col + dc, self.drone.row + dr
        return bool(self.level.is_air(fc, fr))

    def _can_forward(self) -> bool:
        if not self.drone or not self.level or self._is_busy():
            return False
        dc, dr = self.drone.DIR_OFFSETS[self.drone.heading]
        fc, fr = self.drone.col + dc, self.drone.row + dr
        if self.level.is_air(fc, fr):
            return False
        if getattr(self.level, "is_obstacle", lambda c, r: False)(fc, fr):
            return False
        return True

    def _can_pickup(self) -> bool:
        if not self.drone or not self.level or not getattr(self.level, "trashItems", None):
            return False
        if getattr(self.level, "has_bin", lambda: False)() and getattr(self.drone, "carrying_trash", None) is not None:
            return False
        dc, dr = self.drone.col, self.drone.row
        for t in self.level.trashItems:
            if not t.collected and not getattr(t, "is_bin", False):
                tc, tr = self.level.world_to_grid(t.x, t.y)
                if (tc, tr) == (dc, dr):
                    return True
        return False

    def _is_carrying(self) -> bool:
        return bool(self.drone and getattr(self.drone, "carrying_trash", None) is not None)

    def _can_drop(self) -> bool:
        if not self.drone or not self.level or not getattr(self.level, "trashItems", None):
            return False
        dc, dr = self.drone.col, self.drone.row
        for t in self.level.trashItems:
            if not t.collected and getattr(t, "is_bin", False):
                tc, tr = self.level.world_to_grid(t.x, t.y)
                if (tc, tr) == (dc, dr):
                    return True
        return False

    def _bin_pos(self) -> tuple[int, int] | None:
        if not self.level or not hasattr(self.level, "get_bin_positions"):
            return None
        bins = self.level.get_bin_positions()
        return bins[0] if bins else None

    def _trash_pos(self) -> list[tuple[int, int]]:
        if not self.level or not hasattr(self.level, "get_remaining_trash_positions"):
            return []
        return self.level.get_remaining_trash_positions()

    def _nearest_trash(self) -> tuple[int, int] | None:
        if not self.drone or not self.level or not hasattr(self.level, "get_remaining_trash_positions"):
            return None
        trash_positions = self.level.get_remaining_trash_positions()
        if not trash_positions:
            return None
        dc, dr = self.drone.col, self.drone.row
        return min(
            trash_positions,
            key=lambda p: (abs(p[0] - dc) + abs(p[1] - dr), (p[0] - dc) ** 2 + (p[1] - dr) ** 2, p[0], p[1]),
        )

    def _can_activate(self) -> bool:
        if not self.drone or not self.level or not hasattr(self.level, "get_terminal_positions"):
            return False
        return (self.drone.col, self.drone.row) in self.level.get_terminal_positions()

    def _terminal_pos(self) -> tuple[int, int] | None:
        if not self.level or not hasattr(self.level, "get_terminal_positions"):
            return None
        terms = self.level.get_terminal_positions()
        return terms[0] if terms else None

    def _gates_open(self) -> bool:
        if not self.level or not hasattr(self.level, "are_gates_open"):
            return True
        return bool(self.level.are_gates_open())

    def _sleep(self, seconds: float):
        elapsed = 0.0
        while elapsed < seconds and not self._stop_requested:
            time.sleep(0.016)
            elapsed += 0.016

    def _cmd_forward(self) -> bool:
        if not self.drone or not self.level:
            return False
        self.steps_count += 1
        res = self.drone.move_forward(self.level)
        if not res and getattr(self.drone, "crashed", False):
            self._stop_requested = True
            return False
        if res and self.action_delay > 0:
            self._sleep(self.action_delay)
        return res

    def _cmd_left(self) -> bool:
        if not self.drone:
            return False
        self.steps_count += 1
        self.drone.turn_left()
        if self.action_delay > 0:
            self._sleep(self.action_delay)
            self._wait_idle(timeout=1.0)
        return True

    def _cmd_right(self) -> bool:
        if not self.drone:
            return False
        self.steps_count += 1
        self.drone.turn_right()
        if self.action_delay > 0:
            self._sleep(self.action_delay)
            self._wait_idle(timeout=1.0)
        return True

    def _cmd_turn_to(self, direction: str | int) -> bool:
        if not self.drone or getattr(self.drone, "crashed", False):
            return False
        dir_map = {
            "UP": 0, "U": 0, "N": 0,
            "RIGHT": 1, "R": 1, "E": 1,
            "DOWN": 2, "D": 2, "S": 2,
            "LEFT": 3, "L": 3, "W": 3,
        }
        if isinstance(direction, int) and not isinstance(direction, bool):
            diff = direction % 4
        elif isinstance(direction, str):
            key = direction.strip().upper()
            if key not in dir_map:
                raise ValueError(f"Неизвестное направление: {direction!r}. Используйте 'UP', 'RIGHT', 'DOWN', 'LEFT' или 1 / -1")
            diff = (dir_map[key] - self.drone.heading) % 4
        else:
            raise TypeError("turn_to() принимает строку ('UP'/'RIGHT'/'DOWN'/'LEFT') или число (1: вправо, -1: влево)")

        if diff == 1:
            self._cmd_right()
        elif diff == 3:
            self._cmd_left()
        elif diff == 2:
            self._cmd_right()
            self._cmd_right()
        return True

    def _cmd_pickup(self) -> bool:
        if not self.drone:
            return False
        self.steps_count += 1
        self.drone.pickup()
        found = False
        has_bin = bool(self.level and getattr(self.level, "has_bin", lambda: False)())
        already_carrying = getattr(self.drone, "carrying_trash", None) is not None
        if self.level and hasattr(self.level, "trashItems") and not (has_bin and already_carrying):
            dc, dr = self.drone.col, self.drone.row
            for t in self.level.trashItems:
                if not t.collected and not getattr(t, "is_bin", False):
                    tc, tr = self.level.world_to_grid(t.x, t.y)
                    if (tc, tr) == (dc, dr):
                        t.collected = True
                        if has_bin:
                            self.drone.carrying_trash = t
                        if hasattr(self.level, "particles") and self.level.particles:
                            self.level.particles.emit(
                                t.x,
                                t.y,
                                count=16,
                                color=getattr(t, "color", (46, 204, 113)),
                                speed_range=(40.0, 120.0),
                                life_range=(0.25, 0.55),
                                size_range=(2.5, 5.0),
                            )
                        found = True
                        break
        from sound.SoundManager import SoundManager
        sm = SoundManager.get_instance()
        if sm:
            if found:
                sm.play_pickup_success()
            else:
                sm.play_pickup_fail()
        if self.action_delay > 0:
            self._sleep(self.action_delay)
            self._wait_idle(timeout=1.0)
        return True

    def _cmd_drop(self) -> bool:
        if not self.drone:
            return False
        self.steps_count += 1
        dropped = False
        if getattr(self.drone, "carrying_trash", None) is not None and self._can_drop():
            self.drone.carrying_trash = None
            if self.level and hasattr(self.level, "particles") and self.level.particles:
                self.level.particles.emit(
                    self.drone.x,
                    self.drone.y,
                    count=20,
                    color=(78, 225, 190),
                    speed_range=(45.0, 135.0),
                    life_range=(0.3, 0.65),
                    size_range=(2.5, 5.0),
                )
            dropped = True
        from sound.SoundManager import SoundManager
        sm = SoundManager.get_instance()
        if sm:
            if dropped:
                sm.play_drop_success()
            else:
                sm.play_pickup_fail()
        if self.action_delay > 0:
            self._sleep(self.action_delay)
        return dropped

    def _cmd_activate(self) -> bool:
        if not self.drone or not self.level:
            return False
        self.steps_count += 1
        activated = bool(
            hasattr(self.level, "activate_terminal_at")
            and self.level.activate_terminal_at(self.drone.col, self.drone.row)
        )
        from sound.SoundManager import SoundManager
        sm = SoundManager.get_instance()
        if sm:
            if activated:
                sm.play_gate_open()
            else:
                sm.play_pickup_fail()
        if self.action_delay > 0:
            self._sleep(self.action_delay)
        return activated

    def _wait_idle(self, timeout: float = 10.0):
        elapsed = 0.0
        while elapsed < timeout and not self._stop_requested and self._is_busy():
            time.sleep(0.016)
            elapsed += 0.016

    def _trace_before(self, line_no: int, col_start: int, col_end: int, is_check: bool):
        if self._stop_requested:
            return
        self.current_line = line_no
        self.current_span = (line_no, col_start, col_end)
        if self.on_call_step:
            try:
                self.on_call_step(self.current_span)
            except Exception:
                pass
        if is_check and self.action_delay > 0 and self.check_delay > 0:
            self._sleep(self.check_delay)

    def _instrument_ast(self, tree: ast.AST, code: str) -> ast.AST:
        lines_bytes = [ln.encode("utf-8") for ln in code.splitlines()]
        action_cmds = {"forward", "turn_left", "turn_right", "turn_to", "left", "right", "pickup", "drop", "unload", "activate", "hack", "sleep", "wait", "wait_idle"}
        interp = self

        class _CallInstrumenter(ast.NodeTransformer):
            def visit_Call(self, node: ast.Call):
                self.generic_visit(node)
                name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
                if not name or name not in interp.ALL_DRONE_COMMANDS:
                    return node
                lineno = getattr(node, "lineno", 1) - 1
                col_off = getattr(node, "col_offset", 0)
                end_col_off = getattr(node, "end_col_offset", col_off + len(name))
                if 0 <= lineno < len(lines_bytes):
                    lb = lines_bytes[lineno]
                    cs = len(lb[:col_off].decode("utf-8", errors="ignore"))
                    ce = len(lb[:end_col_off].decode("utf-8", errors="ignore"))
                else:
                    cs, ce = col_off, end_col_off
                is_check = name not in action_cmds
                trace_call = ast.Call(
                    func=ast.Name(id="__trace_before__", ctx=ast.Load()),
                    args=[
                        ast.Constant(value=lineno),
                        ast.Constant(value=cs),
                        ast.Constant(value=ce),
                        ast.Constant(value=is_check),
                    ],
                    keywords=[],
                )
                return ast.Subscript(
                    value=ast.Tuple(elts=[trace_call, node], ctx=ast.Load()),
                    slice=ast.Constant(value=1),
                    ctx=ast.Load(),
                )

        transformed = _CallInstrumenter().visit(tree)
        return ast.fix_missing_locations(transformed)

    def _log(self, *args, sep: str = " "):
        text = sep.join(str(a) for a in args)
        print(text)
        self.output_history.append(text)

    def _rebuild_environment(self, **kwargs):
        self.env = {
            "math": math,
            "random": random,
            "time": time,
            "game": self.game,
            "level": self.level,
            "drone": self.drone,
            "blocks": self.level.blocks if self.level else None,
            "trash": self.level.trashItems if self.level else None,
            "forward": self._cmd_forward,
            "turn_left": self._cmd_left,
            "turn_right": self._cmd_right,
            "turn_to": self._cmd_turn_to,
            "left": self._cmd_left,
            "right": self._cmd_right,
            "pickup": self._cmd_pickup,
            "drop": self._cmd_drop,
            "unload": self._cmd_drop,
            "activate": self._cmd_activate,
            "hack": self._cmd_activate,
            "pos": lambda: (self.drone.col, self.drone.row) if self.drone else (-1, -1),
            "get_pos": lambda: (self.drone.col, self.drone.row) if self.drone else (-1, -1),
            "heading": lambda: self.drone.heading if self.drone else 0,
            "heading_name": lambda: ("UP", "RIGHT", "DOWN", "LEFT")[(self.drone.heading if self.drone else 0) % 4],
            "angle": lambda: self.drone.angle if self.drone else 0.0,
            "is_moving": lambda: bool(self.drone and getattr(self.drone, "is_moving", False)),
            "is_turning": lambda: bool(self.drone and getattr(self.drone, "is_turning", False)),
            "is_busy": self._is_busy,
            "is_air": lambda c, r: self.level.is_air(c, r) if self.level else True,
            "is_obstacle": lambda c, r: self.level.is_obstacle(c, r) if self.level and hasattr(self.level, "is_obstacle") else False,
            "front": self._front_tile,
            "front_is_obstacle": self._front_is_obstacle,
            "front_is_air": self._front_is_air,
            "can_forward": self._can_forward,
            "can_pickup": self._can_pickup,
            "has_trash": self._can_pickup,
            "is_carrying": self._is_carrying,
            "has_cargo": self._is_carrying,
            "can_drop": self._can_drop,
            "at_bin": self._can_drop,
            "bin_pos": self._bin_pos,
            "trash_pos": self._trash_pos,
            "nearest_trash": self._nearest_trash,
            "can_activate": self._can_activate,
            "at_terminal": self._can_activate,
            "terminal_pos": self._terminal_pos,
            "gates_open": self._gates_open,
            "sleep": self._sleep,
            "wait": self._sleep,
            "wait_idle": self._wait_idle,
            "log": self._log,
            "__trace_before__": self._trace_before,
        }
        self.env.update(kwargs)

    def execute(self, code: str) -> ExecutionResult:
        self.steps_count = 0
        is_valid, err = self.validate_code(code)
        if not is_valid:
            return ExecutionResult(False, "", err, None)

        out_stream, err_stream = io.StringIO(), io.StringIO()
        res_val, err_msg, ok = None, None, True

        def _tracer(frame, event, arg):
            if event == "line" and frame.f_code.co_filename == "<user_code>":
                line_no = frame.f_lineno - 1
                self.current_line = line_no
                if self.on_line_step:
                    try:
                        self.on_line_step(line_no)
                    except Exception:
                        pass
            return _tracer

        old_trace = sys.gettrace()
        sys.settrace(_tracer)

        with redirect_stdout(out_stream), redirect_stderr(err_stream):
            try:
                try:
                    tree = self._instrument_ast(ast.parse(code, mode="eval"), code)
                    res_val = eval(compile(tree, "<user_code>", "eval"), self.env, self.env)
                except SyntaxError:
                    tree = self._instrument_ast(ast.parse(code, mode="exec"), code)
                    exec(compile(tree, "<user_code>", "exec"), self.env, self.env)
            except Exception as e:
                ok = False
                err_msg = f"{type(e).__name__}: {e}"
            finally:
                sys.settrace(old_trace)
                self.current_line = None
                self.current_span = None
                if self.on_line_step:
                    try:
                        self.on_line_step(None)
                    except Exception:
                        pass
                if self.on_call_step:
                    try:
                        self.on_call_step(None)
                    except Exception:
                        pass

        stdout_val = out_stream.getvalue()
        stderr_val = err_stream.getvalue()
        combined_out = stdout_val + (f"\n{stderr_val}" if stderr_val else "")

        if combined_out:
            self.output_history.extend(combined_out.strip().split("\n"))

        if ok and self.drone and getattr(self.drone, "crashed", False):
            ok = False
            reason = getattr(self.drone, "crash_reason", None)
            err_msg = "Дрон упал в пропасть!" if reason == "fall" else "Дрон разбился о препятствие!"

        return ExecutionResult(ok, combined_out, err_msg, res_val)

    def eval(self, expr: str) -> Any:
        return eval(compile(ast.parse(expr, mode="eval"), "<string>", "eval"), self.env, self.env)

    def get_variable(self, name: str, default: Any = None) -> Any:
        return self.env.get(name, default)

    def set_variable(self, name: str, value: Any):
        self.env[name] = value

    def run_async(self, code: str, on_complete: Any = None):
        self._stop_requested = False

        def _worker():
            res = self.execute(code)
            if on_complete:
                on_complete(res)

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_requested = True
