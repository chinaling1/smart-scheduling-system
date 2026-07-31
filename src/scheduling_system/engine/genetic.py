"""遗传算法实现 — 种群初始化、交叉、变异、选择、适应度评估"""

import random
from typing import List, Tuple, Optional, Callable
from dataclasses import dataclass

from scheduling_system.engine.constraints import SchedulingContext, ConstraintChecker


# 染色体基因：(teaching_plan_id, timeslot_id, classroom_id)
Gene = Tuple[int, int, int]
# 染色体：一组基因构成完整排课方案
Chromosome = List[Gene]


@dataclass
class GeneticConfig:
    """遗传算法配置"""
    population_size: int = 50        # 种群大小
    generations: int = 200           # 迭代代数
    crossover_rate: float = 0.8      # 交叉概率
    mutation_rate: float = 0.1       # 变异概率
    elite_count: int = 2             # 精英保留数量
    tournament_size: int = 5         # 锦标赛选择大小
    stagnation_limit: int = 30       # 停滞代数限制
    early_stop_fitness: float = -1.0  # 提前停止适应度阈值


class GeneticScheduler:
    """遗传算法排课器"""

    def __init__(self, context: SchedulingContext, config: GeneticConfig = None):
        self.ctx = context
        self.config = config or GeneticConfig()
        self.checker = ConstraintChecker(context)

        # 预处理：每个教学计划需要安排的课时数
        self._plan_hours = {}
        for plan in context.teaching_plans:
            self._plan_hours[plan["id"]] = plan.get("weekly_hours", 2)

        # 可用时间段ID列表
        self._timeslot_ids = [ts["id"] for ts in context.timeslots]
        # 教室ID列表
        self._classroom_ids = [room["id"] for room in context.classrooms]

        # 统计
        self.generation_stats = []

    def run(self, on_progress: Callable = None) -> Tuple[Chromosome, float, dict]:
        """执行遗传算法

        Args:
            on_progress: 进度回调 callback(generation, best_fitness, avg_fitness)

        Returns:
            (最佳染色体, 最佳适应度, 统计信息)
        """
        # 1. 初始化种群
        population = self._init_population()
        best_chromosome = None
        best_fitness = float('-inf')
        stagnation = 0

        for gen in range(self.config.generations):
            # 2. 评估适应度
            fitness_scores = [self.checker.calculate_fitness(chrom) for chrom in population]

            # 记录统计
            gen_best = max(fitness_scores)
            gen_avg = sum(fitness_scores) / len(fitness_scores)
            self.generation_stats.append({
                "generation": gen + 1,
                "best": gen_best,
                "avg": gen_avg,
                "worst": min(fitness_scores),
            })

            if on_progress:
                on_progress(gen + 1, gen_best, gen_avg)

            # 3. 更新最佳
            if gen_best > best_fitness:
                best_fitness = gen_best
                best_idx = fitness_scores.index(gen_best)
                best_chromosome = population[best_idx].copy()
                stagnation = 0
            else:
                stagnation += 1

            # 4. 提前停止
            if best_fitness >= self.config.early_stop_fitness:
                break
            if stagnation >= self.config.stagnation_limit:
                break

            # 5. 选择
            parents = self._selection(population, fitness_scores)

            # 6. 交叉
            offspring = self._crossover(parents)

            # 7. 变异
            offspring = self._mutation(offspring)

            # 8. 精英保留 + 新种群
            population = self._elitism(population, fitness_scores) + offspring

            # 确保种群大小
            if len(population) > self.config.population_size:
                population = population[:self.config.population_size]
            elif len(population) < self.config.population_size:
                while len(population) < self.config.population_size:
                    population.append(self._random_chromosome())

        stats = {
            "generations_run": len(self.generation_stats),
            "best_fitness": best_fitness,
            "final_avg": self.generation_stats[-1]["avg"] if self.generation_stats else 0,
            "history": self.generation_stats,
        }
        return best_chromosome or [], best_fitness, stats

    # ──────────────────────────────────────────
    #  种群初始化
    # ──────────────────────────────────────────

    def _init_population(self) -> List[Chromosome]:
        """随机初始化种群"""
        return [self._random_chromosome() for _ in range(self.config.population_size)]

    def _random_chromosome(self) -> Chromosome:
        """生成随机染色体"""
        chrom = []
        for plan_id, hours in self._plan_hours.items():
            for _ in range(hours):
                ts_id = random.choice(self._timeslot_ids) if self._timeslot_ids else 0
                room_id = random.choice(self._classroom_ids) if self._classroom_ids else None
                chrom.append((plan_id, ts_id, room_id))
        return chrom

    # ──────────────────────────────────────────
    #  选择
    # ──────────────────────────────────────────

    def _selection(self, population: List[Chromosome], fitness_scores: List[float]) -> List[Chromosome]:
        """锦标赛选择"""
        selected = []
        for _ in range(self.config.population_size):
            # 随机选 tournament_size 个个体
            candidates = random.sample(
                range(len(population)),
                min(self.config.tournament_size, len(population))
            )
            # 选适应度最高的
            best_idx = max(candidates, key=lambda i: fitness_scores[i])
            selected.append(population[best_idx].copy())
        return selected

    # ──────────────────────────────────────────
    #  交叉
    # ──────────────────────────────────────────

    def _crossover(self, parents: List[Chromosome]) -> List[Chromosome]:
        """均匀交叉"""
        offspring = []
        for i in range(0, len(parents) - 1, 2):
            if random.random() < self.config.crossover_rate:
                child1 = self._uniform_crossover(parents[i], parents[i + 1])
                child2 = self._uniform_crossover(parents[i + 1], parents[i])
                offspring.extend([child1, child2])
            else:
                offspring.extend([parents[i].copy(), parents[i + 1].copy()])

        # 奇数个则直接添加最后一个
        if len(parents) % 2 == 1:
            offspring.append(parents[-1].copy())

        return offspring

    def _uniform_crossover(self, parent1: Chromosome, parent2: Chromosome) -> Chromosome:
        """均匀交叉 — 每个基因以50%概率从父代1或父代2继承"""
        child = []
        min_len = min(len(parent1), len(parent2))
        for i in range(min_len):
            if random.random() < 0.5:
                child.append(parent1[i])
            else:
                child.append(parent2[i])
        return child

    # ──────────────────────────────────────────
    #  变异
    # ──────────────────────────────────────────

    def _mutation(self, population: List[Chromosome]) -> List[Chromosome]:
        """变异操作"""
        for chrom in population:
            for i in range(len(chrom)):
                if random.random() < self.config.mutation_rate:
                    plan_id, _, _ = chrom[i]
                    # 随机改变时间段或教室
                    new_ts = random.choice(self._timeslot_ids) if self._timeslot_ids else 0
                    new_room = random.choice(self._classroom_ids) if self._classroom_ids else None
                    chrom[i] = (plan_id, new_ts, new_room)
        return population

    # ──────────────────────────────────────────
    #  精英保留
    # ──────────────────────────────────────────

    def _elitism(self, population: List[Chromosome], fitness_scores: List[float]) -> List[Chromosome]:
        """精英保留 — 直接保留最优个体到下一代"""
        elite = []
        sorted_indices = sorted(range(len(fitness_scores)), key=lambda i: fitness_scores[i], reverse=True)
        for i in range(min(self.config.elite_count, len(sorted_indices))):
            elite.append(population[sorted_indices[i]].copy())
        return elite
