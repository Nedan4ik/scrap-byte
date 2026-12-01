from __future__ import annotations
import math
import random
from entities.Drone import Drone
from levels.Block import Block
from levels.Level import Level
from levels.Trash import Trash


class Levels:
    COUNT = 5
    LEVEL_TITLES = {
        1: "Орбитальный старт",
        2: "Периметр сканера",
        3: "Нестабильный шлюз",
        4: "Ядро свалки",
        5: "Квантовый шлюз",
    }
    LEVEL_SUBTITLES = {
        1: "Калибровка систем и обход барьеров",
        2: "Сенсоры, ветвление и обход периметра",
        3: "Случайный утилизатор на время",
        4: "Полная автономия в хаотичном секторе",
        5: "Лазерные ворота и взлом терминала",
    }

    @classmethod
    def get_title(cls, index: int) -> str:
        return cls.LEVEL_TITLES.get(index, f"Сектор {index}")

    @classmethod
    def get_subtitle(cls, index: int) -> str:
        return cls.LEVEL_SUBTITLES.get(index, "Спецоперация")

    @classmethod
    def get(cls, index: int) -> Level:
        if index == 2:
            return cls.create_level_2()
        if index == 3:
            return cls.create_level_3()
        if index == 4:
            return cls.create_level_4()
        if index == 5:
            return cls.create_level_5()
        return cls.create_level_1()

    @staticmethod
    def _pick_random_free_cells(lvl: Level, occupied: set[tuple[int, int]], count: int) -> list[tuple[int, int]]:
        free_cells = [
            (c, r)
            for r in range(lvl.rows)
            for c in range(lvl.cols)
            if lvl.is_walkable(c, r) and (c, r) not in occupied
        ]
        if not free_cells:
            return []
        return random.sample(free_cells, min(count, len(free_cells)))

    @staticmethod
    def create_level_1() -> Level:
        rows, cols = 16, 16
        grid: list[list[Block]] = []
        obstacles = {
            (8, 7), (7, 7), (9, 7),
            (5, 10), (11, 10),
            (6, 4), (10, 4),
        }

        for r in range(rows):
            row_blocks: list[Block] = []
            for c in range(cols):
                air = (
                    r < 2 or r >= rows - 2 or c < 2 or c >= cols - 2
                    or (r in (2, 3, rows - 3, rows - 4) and (c <= 3 or c >= cols - 4))
                )
                if air:
                    row_blocks.append(Block(isAir=True))
                elif (c, r) in obstacles:
                    row_blocks.append(Block(isAir=False, is_obstacle=True))
                else:
                    dist = abs(r - rows / 2 + 0.5) + abs(c - cols / 2 + 0.5)
                    col = (58, 70, 92) if dist <= 2.5 else ((46, 54, 70) if (r + c) % 2 == 0 else (42, 50, 64))
                    row_blocks.append(Block(isAir=False, color=col))
            grid.append(row_blocks)

        init_col, init_row = 8, 10
        lvl = Level(blocks=grid, level_index=1)
        cx, cy = lvl.get_block_center(init_col, init_row)
        lvl.drone = Drone(col=init_col, row=init_row, x=cx, y=cy)
        lvl.drone.heading = 0
        lvl.drone.angle = 0.0
        lvl.drone.target_angle = 0.0

        trash_coords = [
            (8, 5, "chip"),
            (11, 8, "board"),
            (5, 8, "core"),
        ]
        items = []
        for c, r, ttype in trash_coords:
            bx, by = lvl.get_block_center(c, r)
            items.append(Trash(bx, by, ttype))
        lvl.trashItems = items

        lvl.info = (
            "СЕКТОР 1: ОРБИТАЛЬНЫЙ СТАРТ\n"
            "===========================\n\n"
            "Привет, новичок! Рады видеть тебя за пультом дрона.\n\n"
            "Добро пожаловать в Scrap-Byte! Твой дрон-утилизатор только что приземлился\n"
            "на заброшенной платформе Сектора 1. Вокруг полно ценного лома, брошенных чипов и плат.\n\n"
            "Внимание: на платформе установлены защитные блоки-препятствия (с оранжевой разметкой).\n"
            "Они абсолютно непроходимы — дрон не сможет через них пролететь, облетай их стороной!\n\n"
            "Твоя задача — расчистить посадочную площадку и собрать все детали.\n"
            "Пиши команды в редакторе кода и отправляй дрон в путь!\n\n"
            "Команды управления дроном:\n"
            "  forward()    - пролететь на 1 клетку вперед\n"
            "  turn_left()  - повернуть дрон налево на 90 градусов\n"
            "  turn_right() - повернуть дрон направо на 90 градусов\n"
            "  pickup()     - подобрать деталь прямо под дроном\n\n"
            "Советы диспетчера:\n"
            "  - Прокладывай маршрут заранее и пиши команды по порядку сверху вниз.\n"
            "  - Облетай барьеры и не подлетай к обрыву платформы!\n"
            "  - Когда закончишь писать команды, нажми зеленую кнопку запуска (▶).\n\n"
            "Удачи в первом вылете, пилот! Собери весь лом!"
        )
        return lvl

    @staticmethod
    def create_level_2() -> Level:
        rows, cols = 16, 16
        grid: list[list[Block]] = []
        obstacles = {
            (4, 4), (11, 5), (10, 12), (3, 11),
            (7, 8), (6, 8), (8, 8),
        }

        for r in range(rows):
            row_blocks: list[Block] = []
            for c in range(cols):
                air = (
                    r < 2 or r >= rows - 2 or c < 2 or c >= cols - 2
                    or (r in (2, 3, rows - 3, rows - 4) and (c <= 3 or c >= cols - 4))
                )
                if air:
                    row_blocks.append(Block(isAir=True))
                elif (c, r) in obstacles:
                    row_blocks.append(Block(isAir=False, is_obstacle=True))
                else:
                    dist = abs(r - rows / 2 + 0.5) + abs(c - cols / 2 + 0.5)
                    col = (54, 68, 88) if dist <= 3.0 else ((44, 52, 68) if (r + c) % 2 == 0 else (40, 48, 62))
                    row_blocks.append(Block(isAir=False, color=col))
            grid.append(row_blocks)

        init_col, init_row = 4, 11
        lvl = Level(blocks=grid, level_index=2)
        cx, cy = lvl.get_block_center(init_col, init_row)
        lvl.drone = Drone(col=init_col, row=init_row, x=cx, y=cy)
        lvl.drone.heading = 0
        lvl.drone.angle = 0.0
        lvl.drone.target_angle = 0.0

        trash_coords = [
            (4, 8, "chip"),
            (4, 5, "board"),
            (7, 5, "chip"),
            (10, 5, "core"),
            (10, 8, "board"),
            (10, 11, "hazardous"),
            (7, 11, "chip"),
        ]
        items = []
        for c, r, ttype in trash_coords:
            bx, by = lvl.get_block_center(c, r)
            items.append(Trash(bx, by, ttype))
        lvl.trashItems = items

        lvl.info = (
            "СЕКТОР 2: ПЕРИМЕТР СКАНЕРА\n"
            "==========================\n\n"
            "Привет, пилот! Поздравляем с переходом в Сектор 2.\n\n"
            "Инженерный отдел активировал сенсоры дрона, разблокировал «if» и цикл «for»!\n"
            "Весь лом в этом секторе лежит вдоль квадратного маршрута с барьерами на углах.\n\n"
            "Теперь ты можешь анализировать пространство перед дроном:\n"
            "  can_forward()       - True, если путь впереди свободен (нет обрыва и препятствий)\n"
            "  front_is_obstacle() - True, если прямо перед дроном стоит блок-препятствие\n"
            "  front_is_air()      - True, если впереди пропасть\n"
            "  can_pickup()        - True, если прямо под дроном лежит лом\n\n"
            "Пример прохождения одним циклом:\n"
            "  for i in range(24):\n"
            "      if can_pickup():\n"
            "          pickup()\n"
            "      if can_forward():\n"
            "          forward()\n"
            "      else:\n"
            "          turn_right()\n\n"
            "Используй цикл «for» и «if», чтобы автоматически обойти весь периметр и собрать весь лом!"
        )
        return lvl

    @staticmethod
    def create_level_3() -> Level:
        rows, cols = 16, 16
        grid: list[list[Block]] = []
        obstacles = {
            (6, 5), (6, 6), (6, 7),
            (10, 8), (10, 9), (10, 10),
            (7, 11), (8, 11),
        }

        for r in range(rows):
            row_blocks: list[Block] = []
            for c in range(cols):
                air = (
                    r < 2 or r >= rows - 2 or c < 2 or c >= cols - 2
                    or (r in (2, 3, rows - 3, rows - 4) and (c <= 3 or c >= cols - 4))
                )
                if air:
                    row_blocks.append(Block(isAir=True))
                elif (c, r) in obstacles:
                    row_blocks.append(Block(isAir=False, is_obstacle=True))
                else:
                    dist = abs(r - rows / 2 + 0.5) + abs(c - cols / 2 + 0.5)
                    col = (54, 68, 88) if dist <= 3.0 else ((44, 52, 68) if (r + c) % 2 == 0 else (40, 48, 62))
                    row_blocks.append(Block(isAir=False, color=col))
            grid.append(row_blocks)

        init_col, init_row = 4, 11
        lvl = Level(blocks=grid, level_index=3)
        cx, cy = lvl.get_block_center(init_col, init_row)
        lvl.drone = Drone(col=init_col, row=init_row, x=cx, y=cy)
        lvl.drone.heading = 0
        lvl.drone.angle = 0.0
        lvl.drone.target_angle = 0.0

        trash_coords = [
            (4, 7, "chip"),
            (8, 5, "board"),
            (11, 9, "core"),
        ]
        occupied = {(init_col, init_row)} | {(c, r) for c, r, _ in trash_coords}
        items = []
        for c, r, ttype in trash_coords:
            bx, by = lvl.get_block_center(c, r)
            items.append(Trash(bx, by, ttype))

        bin_cells = Levels._pick_random_free_cells(lvl, occupied, 1)
        if bin_cells:
            bc, br = bin_cells[0]
            bx, by = lvl.get_block_center(bc, br)
            items.append(Trash(bx, by, "trash_basket"))

        lvl.trashItems = items
        lvl.info = (
            "СЕКТОР 3: НЕСТАБИЛЬНЫЙ ШЛЮЗ\n"
            "============================\n\n"
            "Теперь дрон не может хранить всё на борту — нужно доставлять детали в корзину!\n"
            "При каждом запуске уровня корзина появляется в СЛУЧАЙНОЙ клетке платформы.\n\n"
            "Новые команды и сенсоры:\n"
            "  turn_to(dir)  - повернуть дрон в сторону ('UP', 'RIGHT', 'DOWN', 'LEFT' или 0..3)\n"
            "  drop()        - сбросить деталь в корзину под дроном\n"
            "  is_carrying() - True, если дрон сейчас несёт деталь\n"
            "  can_drop()    - True, если под дроном находится корзина\n"
            "  bin_pos()     - возвращает (col, row) корзины\n"
            "  pos()         - возвращает (col, row) дрона\n\n"
            "Совет: используй цикл «for» и сенсоры, чтобы долететь до лома,\n"
            "подобрать его (pickup()), добраться до bin_pos() и сбросить (drop())!"
        )
        return lvl

    @staticmethod
    def create_level_4() -> Level:
        rows, cols = 16, 16
        grid: list[list[Block]] = []
        obstacles = {
            (5, 5), (5, 6), (5, 9), (5, 10),
            (10, 5), (10, 6), (10, 9), (10, 10),
            (7, 4), (8, 4), (7, 11), (8, 11),
        }

        for r in range(rows):
            row_blocks: list[Block] = []
            for c in range(cols):
                air = (
                    r < 2 or r >= rows - 2 or c < 2 or c >= cols - 2
                    or (r in (2, 3, rows - 3, rows - 4) and (c <= 3 or c >= cols - 4))
                )
                if air:
                    row_blocks.append(Block(isAir=True))
                elif (c, r) in obstacles:
                    row_blocks.append(Block(isAir=False, is_obstacle=True))
                else:
                    dist = abs(r - rows / 2 + 0.5) + abs(c - cols / 2 + 0.5)
                    col = (54, 68, 88) if dist <= 3.0 else ((44, 52, 68) if (r + c) % 2 == 0 else (40, 48, 62))
                    row_blocks.append(Block(isAir=False, color=col))
            grid.append(row_blocks)

        init_col, init_row = 8, 8
        lvl = Level(blocks=grid, level_index=4)
        cx, cy = lvl.get_block_center(init_col, init_row)
        lvl.drone = Drone(col=init_col, row=init_row, x=cx, y=cy)
        lvl.drone.heading = 0
        lvl.drone.angle = 0.0
        lvl.drone.target_angle = 0.0

        occupied = {(init_col, init_row)}
        spawn_types = ["chip", "board", "core", "hazardous", "trash_bin"]
        cells = Levels._pick_random_free_cells(lvl, occupied, len(spawn_types))
        items = []
        for (c, r), ttype in zip(cells, spawn_types):
            bx, by = lvl.get_block_center(c, r)
            items.append(Trash(bx, by, ttype))

        lvl.trashItems = items
        lvl.info = (
            "СЕКТОР 4: ЯДРО СВАЛКИ\n"
            "======================\n\n"
            "Экстремальные условия! И весь лом, и утилизатор (корзина) каждый раз\n"
            "появляются в случайных местах. Зазубренный маршрут здесь не сработает!\n\n"
            "Разблокированы СВОИ ФУНКЦИИ («def») и цикл «while»!\n"
            "Тебе придётся много раз летать: сначала к каждой из 4 деталей, потом к корзине.\n"
            "Вынеси навигацию в свою функцию `def go_to(gx, gy):` — без дублирования\n"
            "ты легко уложишься в лимит строк и заберёшь 3 звезды!\n\n"
            "Команды и радар:\n"
            "  trash_pos()   - список (col, row) всех оставшихся деталей\n"
            "  bin_pos()     - координаты (col, row) утилизатора\n"
            "  is_carrying() - несёт ли дрон деталь\n"
            "  can_drop()    - стоит ли дрон над утилизатором\n"
            "  drop()        - выгрузить деталь в утилизатор\n\n"
            "Пример структуры с функцией:\n"
            "  def go_to(gx, gy):\n"
            "      # алгоритм перелёта к (gx, gy)\n"
            "      ...\n\n"
            "  while trash_pos():\n"
            "      tx, ty = trash_pos()[0]\n"
            "      go_to(tx, ty)\n"
            "      pickup()\n"
            "      bx, by = bin_pos()\n"
            "      go_to(bx, by)\n"
            "      drop()"
        )
        return lvl

    @staticmethod
    def create_level_5() -> Level:
        rows, cols = 16, 16
        grid: list[list[Block]] = []
        gate_coords = {(8, 7), (8, 8)}
        terminal_coords = {(5, 5)}
        obstacles = {(8, r) for r in range(2, 14) if (8, r) not in gate_coords} | {
            (5, 8), (5, 9), (11, 7), (11, 8),
        }

        for r in range(rows):
            row_blocks: list[Block] = []
            for c in range(cols):
                air = (
                    r < 2 or r >= rows - 2 or c < 2 or c >= cols - 2
                    or (r in (2, 3, rows - 3, rows - 4) and (c <= 3 or c >= cols - 4))
                )
                if air:
                    row_blocks.append(Block(isAir=True))
                elif (c, r) in gate_coords:
                    row_blocks.append(Block(isAir=False, is_gate=True, gate_open=False))
                elif (c, r) in obstacles:
                    row_blocks.append(Block(isAir=False, is_obstacle=True))
                else:
                    dist = abs(r - rows / 2 + 0.5) + abs(c - cols / 2 + 0.5)
                    col = (54, 68, 88) if dist <= 3.0 else ((44, 52, 68) if (r + c) % 2 == 0 else (40, 48, 62))
                    row_blocks.append(Block(isAir=False, is_terminal=((c, r) in terminal_coords), color=col))
            grid.append(row_blocks)

        init_col, init_row = 4, 11
        lvl = Level(blocks=grid, level_index=5)
        cx, cy = lvl.get_block_center(init_col, init_row)
        lvl.drone = Drone(col=init_col, row=init_row, x=cx, y=cy)
        lvl.drone.heading = 0
        lvl.drone.angle = 0.0
        lvl.drone.target_angle = 0.0

        trash_coords = [
            (4, 7, "chip"),
            (11, 5, "board"),
            (12, 9, "core"),
            (10, 11, "hazardous"),
        ]
        occupied = {(init_col, init_row)} | terminal_coords | {(c, r) for c, r, _ in trash_coords}
        items = []
        for c, r, ttype in trash_coords:
            bx, by = lvl.get_block_center(c, r)
            items.append(Trash(bx, by, ttype))

        left_free = [
            (c, r)
            for r in range(4, 12)
            for c in range(3, 8)
            if lvl.is_walkable(c, r) and (c, r) not in occupied
        ]
        if left_free:
            bc, br = random.choice(left_free)
            bx, by = lvl.get_block_center(bc, br)
            items.append(Trash(bx, by, "trash_bin"))

        lvl.trashItems = items
        lvl.info = (
            "СЕКТОР 5: КВАНТОВЫЙ ШЛЮЗ\n"
            "=========================\n\n"
            "Путь в правую половину сектора перекрыт ЛАЗЕРНЫМИ ВОРОТАМИ!\n"
            "Чтобы их открыть, долети до синего терминала и взломай его.\n\n"
            "Новые команды и сенсоры:\n"
            "  activate()     - активировать терминал под дроном (открывает все ворота)\n"
            "  can_activate() - True, если под дроном есть активный терминал\n"
            "  terminal_pos() - координаты (col, row) терминала\n"
            "  gates_open()   - True, если лазерные ворота уже открыты\n\n"
            "Тактика: сначала взломай terminal_pos() через activate(), затем\n"
            "пролетай через открытые ворота и доставь весь лом в bin_pos()!"
        )
        return lvl