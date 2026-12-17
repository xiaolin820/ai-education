from manim import *

config.background_color = WHITE

class y_x_2_0_1_20260131_022254(Scene):
    def construct(self):
        # Step 1: Draw coordinate axes, parabola, and shaded area
        axes = Axes(
            x_range=[-0.2, 1.5, 0.5],
            y_range=[-0.2, 1.5, 0.5],
            axis_config={"color": BLACK},
            x_length=6,
            y_length=6,
        ).shift(LEFT * 3)
        x_label = Text("x", color=BLACK).next_to(axes.x_axis.get_end(), RIGHT, buff=0.2)
        y_label = Text("y", color=BLACK).next_to(axes.y_axis.get_end(), UP, buff=0.2)
        parabola = axes.plot(lambda x: x**2, x_range=[0, 1], color=BLUE)
        area = axes.get_area(parabola, x_range=[0, 1], color=BLUE_A, opacity=0.5)
        point_0 = axes.coords_to_point(0, 0)
        point_1 = axes.coords_to_point(1, 0)
        dot_0 = Dot(point_0, color=BLACK)
        dot_1 = Dot(point_1, color=BLACK)
        label_0 = Text("0", color=BLACK, font_size=24).next_to(dot_0, DOWN, buff=0.1)
        label_1 = Text("1", color=BLACK, font_size=24).next_to(dot_1, DOWN, buff=0.1)
        integral_text = Text("∫₀¹ x² dx", color=BLACK).scale(0.8).to_edge(UP).shift(RIGHT * 3)

        self.play(Create(axes), Write(x_label), Write(y_label))
        self.play(Create(parabola))
        self.play(FadeIn(area), Create(dot_0), Create(dot_1), Write(label_0), Write(label_1))
        self.play(Write(integral_text))
        explanation1 = Text("同学们好，我们要求 y = x² 在 [0,1] 上的定积分。从几何上看，这就是求这条抛物线从 x=0 到 x=1 这一段，与 x 轴所围成的那块曲边梯形的面积。我们的任务就是计算这个面积的大小。", color=BLACK, font_size=24).scale_to_fit_width(config.frame_width - 2).to_edge(DOWN)
        self.play(Write(explanation1))
        self.wait(2)
        self.play(FadeOut(explanation1))

        # Step 2: Show indefinite integral formula and derivation
        formula = Text("∫ xⁿ dx = xⁿ⁺¹/(n+1) + C", color=BLACK).scale(0.7).to_edge(UP).shift(RIGHT * 3)
        self.play(Transform(integral_text, formula))
        n_eq_2 = Text("n = 2", color=RED).scale(0.7).next_to(formula, DOWN, buff=0.5)
        self.play(Write(n_eq_2))
        derivation = Text("∫ x² dx = x²⁺¹/(2+1) + C = x³/3 + C", color=BLACK).scale(0.7).next_to(n_eq_2, DOWN, buff=0.5)
        self.play(Write(derivation))
        highlight_box = SurroundingRectangle(derivation[10:15], color=RED, buff=0.1)
        self.play(Create(highlight_box))
        arrow = Arrow(start=highlight_box.get_bottom(), end=highlight_box.get_bottom() + DOWN, color=RED, buff=0.1)
        label_primitive = Text("原函数", color=RED, font_size=24).next_to(arrow.get_end(), DOWN, buff=0.1)
        self.play(Create(arrow), Write(label_primitive))
        explanation2 = Text("要计算定积分，我们需要先找到被积函数 x² 的一个原函数。还记得幂函数的积分公式吗？x的n次方积分，等于指数加1，再除以新的指数。对于 x²，指数2加1等于3，所以原函数就是 x³ 除以3，再加上常数C。", color=BLACK, font_size=24).scale_to_fit_width(config.frame_width - 2).to_edge(DOWN)
        self.play(Write(explanation2))
        self.wait(2)
        self.play(FadeOut(explanation2), FadeOut(n_eq_2), FadeOut(highlight_box), FadeOut(arrow), FadeOut(label_primitive))

        # Step 3: Newton-Leibniz formula and evaluation
        nl_formula = Text("∫ₐᵇ f(x) dx = F(b) - F(a)", color=BLACK).scale(0.7).to_edge(UP).shift(RIGHT * 3)
        self.play(Transform(integral_text, nl_formula), Transform(derivation, nl_formula))
        a_sub = Text("a = 0", color=BLUE).scale(0.6).next_to(nl_formula, DOWN, buff=0.5).shift(LEFT * 1)
        b_sub = Text("b = 1", color=BLUE).scale(0.6).next_to(nl_formula, DOWN, buff=0.5).shift(RIGHT * 1)
        f_sub = Text("F(x) = x³/3", color=BLUE).scale(0.6).next_to(a_sub, DOWN, buff=0.5)
        self.play(Write(a_sub), Write(b_sub), Write(f_sub))
        f1_calc = Text("F(1) = (1)³/3 = 1/3", color=BLACK).scale(0.6).next_to(f_sub, DOWN, buff=0.5)
        f0_calc = Text("F(0) = (0)³/3 = 0", color=BLACK).scale(0.6).next_to(f1_calc, DOWN, buff=0.5)
        self.play(Write(f1_calc))
        self.play(Write(f0_calc))
        arrow_f1 = Arrow(start=nl_formula.get_bottom(), end=f1_calc.get_top(), color=GREEN, buff=0.1)
        arrow_f0 = Arrow(start=nl_formula.get_bottom(), end=f0_calc.get_top(), color=GREEN, buff=0.1)
        self.play(Create(arrow_f1), Create(arrow_f0))
        explanation3 = Text("找到了原函数，我们就可以使用微积分基本定理，也就是牛顿-莱布尼茨公式。它告诉我们，函数在区间 [a, b] 上的定积分，等于它的任意一个原函数在 b 点的值减去在 a 点的值。这里 a=0, b=1，原函数 F(x) = x³/3。所以我们接下来要计算 F(1) 减去 F(0)。", color=BLACK, font_size=24).scale_to_fit_width(config.frame_width - 2).to_edge(DOWN)
        self.play(Write(explanation3))
        self.wait(2)
        self.play(FadeOut(explanation3), FadeOut(arrow_f1), FadeOut(arrow_f0))

        # Step 4: Final calculation and result
        final_eq = Text("1/3 - 0 = 1/3", color=BLACK).scale(0.8).next_to(f0_calc, DOWN, buff=0.8)
        self.play(Write(final_eq))
        result_box = SurroundingRectangle(final_eq[8:], color=RED, buff=0.2)
        self.play(Create(result_box))
        result_label = Text("1/3", color=RED, font_size=36).move_to(axes.coords_to_point(0.5, 0.25))
        self.play(Write(result_label))
        explanation4 = Text("最后一步很简单，把两个值相减：1/3 减去 0，结果就是 1/3。所以，y = x² 在 [0,1] 上的定积分等于 1/3。这意味着，我们一开始看到的那个曲边梯形的面积，就是 1/3 个平方单位。", color=BLACK, font_size=24).scale_to_fit_width(config.frame_width - 2).to_edge(DOWN)
        self.play(Write(explanation4))
        self.wait(3)
        self.play(FadeOut(explanation4))
        self.wait(2)