"""
综合工程问题（协作机器人悬臂式大臂）驱动《材料力学》教学（西电）
Streamlit Web版 - 交互式学习与评分系统

功能：
1. 六轴机器人3D可视化
2. 模型简化（机器人→悬臂梁）
3. 基本变形：轴向拉压、扭转、弯曲（交互式学习）
4. 组合变形 + 应力云图
5. 主应力 + 莫尔圆
6. 四种强度理论对比
7. 刚度校核 + 挠曲线
8. 压杆稳定性 + 失稳模态
9. 交互式引导学习（思考→回答→反馈→结果）
10. 学生评分系统
11. 学习进度追踪
12. 导出学习记录
"""

import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from matplotlib.patches import Circle, Rectangle
import pandas as pd
import time
import os
from datetime import datetime
import json

# 页面配置
st.set_page_config(
    page_title="材料力学智能体 - 协作机器人臂分析",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 中文字体设置
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


# ==================== 学生记录系统 ====================

class StudentRecordSystem:
    """学生学习记录与评分系统"""
    
    def __init__(self):
        self.record_file = "student_records.csv"
        self.score_weights = {
            "simplification": 10,   # 模型简化
            "axial": 10,            # 轴向拉压
            "torsion": 10,          # 扭转
            "bending": 10,          # 弯曲
            "combined": 10,         # 组合变形
            "principal": 10,        # 主应力
            "strength": 10,         # 强度理论
            "stiffness": 10,        # 刚度校核
            "buckling": 10,         # 压杆稳定
        }
        self.total_score = 100
        
    def initialize_session(self, student_id):
        """初始化会话状态用于追踪"""
        if "student_id" not in st.session_state:
            st.session_state.student_id = student_id
        if "session_start" not in st.session_state:
            st.session_state.session_start = datetime.now().isoformat()
        if "answers" not in st.session_state:
            st.session_state.answers = {}
        if "scores" not in st.session_state:
            st.session_state.scores = {}
        if "attempts" not in st.session_state:
            st.session_state.attempts = {}
        if "learning_steps" not in st.session_state:
            st.session_state.learning_steps = {}
        if "score_calculated" not in st.session_state:
            st.session_state.score_calculated = False
        if "total_score" not in st.session_state:
            st.session_state.total_score = 0
        if "completed_modules" not in st.session_state:
            st.session_state.completed_modules = []
    
    def record_answer(self, module_name, student_answer, correct_answer, is_correct):
        """记录学生的回答"""
        if module_name not in st.session_state.answers:
            st.session_state.answers[module_name] = []
        st.session_state.answers[module_name].append({
            "answer": student_answer,
            "correct": is_correct,
            "timestamp": datetime.now().isoformat()
        })
        
        if module_name not in st.session_state.attempts:
            st.session_state.attempts[module_name] = 0
        st.session_state.attempts[module_name] += 1
        
        if is_correct and module_name not in st.session_state.completed_modules:
            st.session_state.completed_modules.append(module_name)
        
        if module_name not in st.session_state.scores:
            st.session_state.scores[module_name] = 0
        
        # 更新得分（第一次正确得满分，后续尝试得部分分数）
        if is_correct:
            attempts = st.session_state.attempts[module_name]
            if attempts == 1:
                st.session_state.scores[module_name] = self.score_weights[module_name]
            elif attempts == 2:
                st.session_state.scores[module_name] = max(
                    st.session_state.scores[module_name], 
                    int(self.score_weights[module_name] * 0.8)
                )
            elif attempts == 3:
                st.session_state.scores[module_name] = max(
                    st.session_state.scores[module_name], 
                    int(self.score_weights[module_name] * 0.5)
                )
            else:
                st.session_state.scores[module_name] = max(
                    st.session_state.scores[module_name], 
                    int(self.score_weights[module_name] * 0.2)
                )
        
        # 计算总分
        self.calculate_total_score()
    
    def calculate_total_score(self):
        """计算总分"""
        total = sum(st.session_state.scores.values())
        st.session_state.total_score = min(total, self.total_score)
        st.session_state.score_calculated = True
    
    def get_score_summary(self, student_id):
        """获取学生得分汇总"""
        summary = {
            "student_id": student_id,
            "session_start": st.session_state.session_start,
            "total_score": st.session_state.total_score,
            "completed_modules": len(st.session_state.completed_modules),
            "total_modules": len(self.score_weights),
            "module_scores": dict(st.session_state.scores),
            "module_attempts": dict(st.session_state.attempts),
            "answers": dict(st.session_state.answers),
            "completion_rate": len(st.session_state.completed_modules) / len(self.score_weights) * 100
        }
        return summary
    
    def save_record(self, student_id):
        """保存记录到CSV文件"""
        try:
            record_file = f"records_{student_id}.csv"
            data = {
                "student_id": student_id,
                "session_start": st.session_state.session_start,
                "timestamp": datetime.now().isoformat(),
                "total_score": st.session_state.total_score,
                "completed_modules": len(st.session_state.completed_modules),
                "total_modules": len(self.score_weights),
                "module_scores": json.dumps(dict(st.session_state.scores)),
                "module_attempts": json.dumps(dict(st.session_state.attempts)),
                "answers": json.dumps({k: [a["answer"] for a in v] for k, v in st.session_state.answers.items()}),
                "correctness": json.dumps({k: [a["correct"] for a in v] for k, v in st.session_state.answers.items()})
            }
            df = pd.DataFrame([data])
            if os.path.exists(record_file):
                existing = pd.read_csv(record_file)
                df = pd.concat([existing, df], ignore_index=True)
            df.to_csv(record_file, index=False)
            return True
        except Exception as e:
            st.error(f"保存记录出错: {e}")
            return False
    
    def get_grade(self, score):
        """将分数转换为等级"""
        if score >= 90:
            return "A", "优秀！继续加油！🌟"
        elif score >= 80:
            return "B", "良好！很不错！👍"
        elif score >= 70:
            return "C", "中等，再接再厉！📚"
        elif score >= 60:
            return "D", "需要更多练习 💪"
        else:
            return "F", "建议重新学习相关章节 📖"
    
    def get_progress_message(self, completed, total):
        """获取进度信息"""
        ratio = completed / total
        if ratio >= 0.9:
            return "🎉 太棒了！你快要完成了！"
        elif ratio >= 0.7:
            return "🚀 进展很好！继续努力！"
        elif ratio >= 0.5:
            return "📚 进度不错！已经完成一半了！"
        elif ratio >= 0.3:
            return "💪 正在进步！保持专注！"
        else:
            return "🌟 欢迎开始你的学习之旅！"


# ==================== 计算函数 ====================

def calculate_mechanics(L, d, F_x, T, F_z, F_y, sigma_y, n):
    """材料力学核心计算"""
    
    # 圆截面几何性质
    A = np.pi * (d/2)**2
    I = np.pi * d**4 / 64
    W = np.pi * d**3 / 32
    I_p = np.pi * d**4 / 32
    W_p = np.pi * d**3 / 16
    i = d / 4
    
    # 内力
    M = np.sqrt(F_z**2 + F_y**2) * L
    M_z = F_z * L
    M_y = F_y * L
    
    # 基本变形应力
    sigma_axial = F_x / A
    tau_torsion = T / W_p
    sigma_bending = M / W
    sigma_bending_z = M_z / W
    sigma_bending_y = M_y / W
    
    # 组合变形
    sigma_x = sigma_axial + sigma_bending
    tau_xy = tau_torsion
    
    # 主应力
    sigma_1 = sigma_x/2 + np.sqrt((sigma_x/2)**2 + tau_xy**2)
    sigma_2 = 0
    sigma_3 = sigma_x/2 - np.sqrt((sigma_x/2)**2 + tau_xy**2)
    
    # 四种强度理论
    mu = 0.3
    sigma_r1 = sigma_1
    sigma_r2 = sigma_1 - mu * (sigma_2 + sigma_3)
    sigma_r3 = sigma_1 - sigma_3
    sigma_r4 = np.sqrt(sigma_x**2 + 3*tau_xy**2)
    sigma_allow = sigma_y / n
    
    # 安全系数
    safety_factors = {
        "最大拉应力理论": sigma_y / sigma_r1 if sigma_r1 > 0 else 999,
        "最大拉应变理论": sigma_y / sigma_r2 if sigma_r2 > 0 else 999,
        "最大切应力理论": sigma_y / sigma_r3 if sigma_r3 > 0 else 999,
        "畸变能理论": sigma_y / sigma_r4 if sigma_r4 > 0 else 999,
    }
    
    # 刚度校核
    F = np.sqrt(F_z**2 + F_y**2)
    delta = F * L**3 / (3 * 71e9 * I) if I > 0 else 0
    delta_allow = L / 200
    stiffness_safe = delta <= delta_allow
    
    # 压杆稳定
    lambda_val = 2 * L / i if i > 0 else 0
    lambda_p = np.sqrt(71e9 / sigma_y) * np.pi
    if lambda_val < lambda_p:
        stability_safe = True
        stability_msg = "短粗杆，不会发生弹性失稳"
    else:
        stability_safe = False
        P_cr = np.pi**2 * 71e9 * I / (2 * L)**2
        stability_msg = f"细长杆，欧拉临界力 P_cr = {P_cr/1000:.2f} kN"
    
    strength_safe = sigma_r4 <= sigma_allow
    
    return {
        "geometry": {"A": A, "I": I, "W": W, "I_p": I_p, "W_p": W_p, "i": i},
        "stresses": {"axial": sigma_axial, "torsion": tau_torsion, "bending": sigma_bending, 
                     "bending_z": sigma_bending_z, "bending_y": sigma_bending_y,
                     "combined": sigma_x, "shear": tau_xy},
        "principal": {"sigma1": sigma_1, "sigma2": sigma_2, "sigma3": sigma_3},
        "strength_theories": {"r1": sigma_r1, "r2": sigma_r2, "r3": sigma_r3, 
                              "r4": sigma_r4, "allow": sigma_allow},
        "safety_factors": safety_factors,
        "stiffness": {"delta": delta, "delta_allow": delta_allow, "safe": stiffness_safe},
        "stability": {"lambda": lambda_val, "lambda_p": lambda_p, "safe": stability_safe, "msg": stability_msg},
        "strength_safe": strength_safe,
        "L": L, "d": d,
        "F_x": F_x, "T": T, "F_z": F_z, "F_y": F_y, "M": M,
        "sigma_y": sigma_y, "n": n,
    }


# ==================== 绘图函数 ====================

def draw_robot_3d():
    """绘制3D机器人示意图"""
    fig = plt.figure(figsize=(8, 6))
    ax = fig.add_subplot(111, projection='3d')
    ax.set_xlim(-1, 1)
    ax.set_ylim(-1, 1)
    ax.set_zlim(0, 1.5)
    ax.set_xlabel('X')
    ax.set_ylabel('Y')
    ax.set_zlabel('Z')
    ax.set_title('六轴协作机器人', fontsize=14)
    
    joints = [(0,0,0), (0,0,0.3), (0.4,0,0.6), (0.7,0,0.7), (0.85,0.15,0.7), (0.95,0.25,0.7)]
    for i in range(len(joints)-1):
        ax.plot([joints[i][0], joints[i+1][0]],
               [joints[i][1], joints[i+1][1]],
               [joints[i][2], joints[i+1][2]], 'b-', linewidth=3)
    for j in joints:
        ax.scatter(*j, color='red', s=50)
    
    base_x = [-0.2, 0.2, 0.2, -0.2, -0.2]
    base_y = [-0.2, -0.2, 0.2, 0.2, -0.2]
    base_z = [0, 0, 0, 0, 0]
    ax.plot(base_x, base_y, base_z, 'k-', linewidth=2)
    return fig


def draw_model_simplification(L, d):
    """绘制模型简化图"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    
    # 左图：机器人示意
    joints_x = [0, 0, 0.4, 0.7, 0.85, 0.95]
    joints_y = [0, 0.3, 0.6, 0.7, 0.7, 0.7]
    for i in range(len(joints_x)-1):
        ax1.plot([joints_x[i], joints_x[i+1]], [joints_y[i], joints_y[i+1]], 'b-', linewidth=3)
    ax1.scatter(joints_x, joints_y, color='red', s=50)
    ax1.set_title('六轴机器人(实际结构)', fontsize=12)
    ax1.axis('off')
    
    # 右图：简化模型
    ax2.plot([0, L], [0, 0], 'b-', linewidth=4)
    ax2.fill_between([0, 0.02], [-d/2, -d/2], [d/2, d/2], color='gray', alpha=0.7)
    ax2.plot([L], [0], 'ro', markersize=8, label='自由端')
    ax2.annotate('固定端', xy=(0, 0), xytext=(-0.08, -0.06))
    ax2.annotate('自由端', xy=(L, 0), xytext=(L+0.05, 0.03))
    ax2.set_xlim(-0.15, L+0.15)
    ax2.set_ylim(-0.12, 0.12)
    ax2.set_xlabel('长度 [m]')
    ax2.set_title('简化模型：一端固定悬臂梁(圆截面)', fontsize=12)
    ax2.grid(True, alpha=0.3)
    ax2.set_aspect('equal')
    
    plt.tight_layout()
    return fig


def draw_stress_contour(d, sigma_x, tau_xy):
    """绘制应力云图"""
    r = np.linspace(0, d/2, 50)
    theta = np.linspace(0, 2*np.pi, 50)
    R, Theta = np.meshgrid(r, theta)
    X = R * np.cos(Theta)
    Y = R * np.sin(Theta)
    
    sigma_dist = sigma_x * Y / (d/2)
    sigma_von_mises = np.sqrt(sigma_dist**2 + 3*tau_xy**2)
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))
    
    contour1 = ax1.contourf(X*1000, Y*1000, sigma_dist/1e6, levels=20, cmap='RdBu_r')
    ax1.set_aspect('equal')
    ax1.set_title('正应力 σ_x 分布 (MPa)')
    ax1.set_xlabel('X [mm]')
    ax1.set_ylabel('Y [mm]')
    plt.colorbar(contour1, ax=ax1)
    
    contour2 = ax2.contourf(X*1000, Y*1000, sigma_von_mises/1e6, levels=20, cmap='jet')
    ax2.set_aspect('equal')
    ax2.set_title('相当应力 σ_r4 分布 (MPa)')
    ax2.set_xlabel('X [mm]')
    ax2.set_ylabel('Y [mm]')
    plt.colorbar(contour2, ax=ax2)
    
    plt.tight_layout()
    return fig


def draw_mohr_circle(sigma_x, tau_xy, sigma_allow):
    """绘制莫尔圆"""
    center = sigma_x / 2
    radius = np.sqrt((sigma_x/2)**2 + tau_xy**2)
    theta = np.linspace(0, 2*np.pi, 100)
    circle_x = center + radius * np.cos(theta)
    circle_y = radius * np.sin(theta)
    
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot(circle_x/1e6, circle_y/1e6, 'b-', linewidth=2)
    ax.axhline(y=0, color='black', linewidth=0.5)
    ax.axvline(x=0, color='black', linewidth=0.5)
    ax.plot(sigma_x/1e6, tau_xy/1e6, 'ro', markersize=8, label='应力点')
    ax.plot(center/1e6, 0, 'go', markersize=8, label='圆心')
    sigma_1 = center + radius
    sigma_3 = center - radius
    ax.plot(sigma_1/1e6, 0, 'r*', markersize=12, label=f'σ₁={sigma_1/1e6:.2f}MPa')
    ax.plot(sigma_3/1e6, 0, 'r*', markersize=12, label=f'σ₃={sigma_3/1e6:.2f}MPa')
    ax.axvline(x=sigma_allow/1e6, color='g', linestyle='--', linewidth=2, label=f'许用应力 {sigma_allow/1e6:.0f}MPa')
    ax.set_xlabel('σ [MPa]')
    ax.set_ylabel('τ [MPa]')
    ax.set_title('莫尔圆')
    ax.grid(True, alpha=0.3)
    ax.legend()
    ax.axis('equal')
    return fig


def draw_deflection_curve(L, delta, delta_allow):
    """绘制挠曲线"""
    x = np.linspace(0, L, 50)
    y_deflect = delta * (3*(x/L)**2 - (x/L)**3) / 2
    
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(x*1000, y_deflect*1000, 'b-', linewidth=2)
    ax.fill_between(x*1000, 0, y_deflect*1000, alpha=0.3, color='blue')
    ax.axhline(y=delta_allow*1000, color='r', linestyle='--', label=f'许用挠度 {delta_allow*1000:.2f}mm')
    ax.set_xlabel('位置 x [mm]')
    ax.set_ylabel('挠度 δ [mm]')
    ax.set_title(f'悬臂梁挠曲线 (端部挠度 = {delta*1000:.3f} mm)')
    ax.legend()
    ax.grid(True, alpha=0.3)
    return fig


def draw_buckling_mode(L):
    """绘制失稳模态"""
    fig, ax = plt.subplots(figsize=(6, 5))
    x = np.linspace(0, L, 100)
    mode_shape = 1 - np.cos(np.pi * x / (2*L))
    ax.plot(x*1000, mode_shape, 'b-', linewidth=2)
    ax.fill_between(x*1000, 0, mode_shape, alpha=0.3, color='blue')
    ax.set_xlabel('位置 x [mm]')
    ax.set_ylabel('横向位移')
    ax.set_title('一阶失稳模态 (μ=2, 一端固定一端自由)')
    ax.grid(True, alpha=0.3)
    return fig


def draw_axial_contour(d, sigma_axial):
    """绘制轴向应力云图"""
    r = np.linspace(0, d/2, 30)
    theta = np.linspace(0, 2*np.pi, 60)
    R, Theta = np.meshgrid(r, theta)
    X = R * np.cos(Theta)
    Y = R * np.sin(Theta)
    sigma = np.ones_like(X) * sigma_axial
    
    fig, ax = plt.subplots(figsize=(5, 4))
    contour = ax.contourf(X*1000, Y*1000, sigma/1e6, levels=15, cmap='RdBu_r')
    ax.set_aspect('equal')
    ax.set_title(f'轴向应力云图\nσ = {sigma_axial/1e6:.3f} MPa', fontsize=11)
    ax.set_xlabel('X [mm]')
    ax.set_ylabel('Y [mm]')
    plt.colorbar(contour, ax=ax, label='应力 [MPa]')
    return fig


def draw_torsion_contour(d, tau_torsion):
    """绘制扭转切应力云图"""
    r = np.linspace(0, d/2, 30)
    theta = np.linspace(0, 2*np.pi, 60)
    R, Theta = np.meshgrid(r, theta)
    X = R * np.cos(Theta)
    Y = R * np.sin(Theta)
    tau = tau_torsion * R / (d/2)
    
    fig, ax = plt.subplots(figsize=(5, 4))
    contour = ax.contourf(X*1000, Y*1000, tau/1e6, levels=15, cmap='hot')
    ax.set_aspect('equal')
    ax.set_title(f'扭转切应力云图\nτ_max = {tau_torsion/1e6:.3f} MPa', fontsize=11)
    ax.set_xlabel('X [mm]')
    ax.set_ylabel('Y [mm]')
    plt.colorbar(contour, ax=ax, label='切应力 [MPa]')
    return fig


def draw_bending_contour(d, M, I):
    """绘制弯曲应力云图"""
    r = np.linspace(0, d/2, 30)
    theta = np.linspace(0, 2*np.pi, 60)
    R, Theta = np.meshgrid(r, theta)
    X = R * np.cos(Theta)
    Y = R * np.sin(Theta)
    sigma_bending = M * Y / I if I > 0 else 0
    
    fig, ax = plt.subplots(figsize=(5, 4))
    contour = ax.contourf(X*1000, Y*1000, sigma_bending/1e6, levels=15, cmap='RdBu_r')
    ax.set_aspect('equal')
    ax.axhline(y=0, color='black', linestyle='--', linewidth=1, label='中性轴')
    ax.set_title(f'弯曲应力云图\nσ_max = {np.max(np.abs(sigma_bending))/1e6:.3f} MPa', fontsize=11)
    ax.set_xlabel('X [mm]')
    ax.set_ylabel('Y [mm]')
    plt.colorbar(contour, ax=ax, label='应力 [MPa]')
    ax.legend()
    return fig


def draw_combined_contour(d, sigma_axial, M, I):
    """绘制组合变形应力云图"""
    r = np.linspace(0, d/2, 30)
    theta = np.linspace(0, 2*np.pi, 60)
    R, Theta = np.meshgrid(r, theta)
    X = R * np.cos(Theta)
    Y = R * np.sin(Theta)
    sigma_bending = M * Y / I if I > 0 else 0
    sigma_combined = sigma_axial + sigma_bending
    
    fig, ax = plt.subplots(figsize=(5, 4))
    contour = ax.contourf(X*1000, Y*1000, sigma_combined/1e6, levels=15, cmap='RdBu_r')
    ax.set_aspect('equal')
    y_neutral = -sigma_axial * I / M if M != 0 else 0
    ax.axhline(y=y_neutral*1000, color='black', linestyle='--', linewidth=1, label='中性轴')
    ax.set_title(f'组合变形应力云图\nσ_max = {np.max(np.abs(sigma_combined))/1e6:.3f} MPa', fontsize=11)
    ax.set_xlabel('X [mm]')
    ax.set_ylabel('Y [mm]')
    plt.colorbar(contour, ax=ax, label='应力 [MPa]')
    ax.legend()
    return fig


# ==================== 交互式学习函数 ====================

def show_learning_step(step_key, title, question, hint, answer, correct_key, record_system):
    """显示交互式学习步骤"""
    
    # 初始化会话状态
    if f"{step_key}_answered" not in st.session_state:
        st.session_state[f"{step_key}_answered"] = False
        st.session_state[f"{step_key}_correct"] = False
        st.session_state[f"{step_key}_attempts"] = 0
        st.session_state[f"{step_key}_shown"] = False
    
    st.markdown(f"### 💡 {title}")
    st.markdown(f"**问题：** {question}")
    
    # 显示可得分数
    points = record_system.score_weights.get(step_key, 10)
    st.caption(f"📊 本题分值：{points} 分（第一次回答正确得满分）")
    
    if hint:
        with st.expander("💭 需要提示吗？"):
            st.markdown(hint)
    
    user_answer = st.text_input("你的回答：", key=f"{step_key}_input")
    
    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        if st.button("✅ 提交答案", key=f"{step_key}_submit"):
            st.session_state[f"{step_key}_attempts"] += 1
            if user_answer.strip():
                if correct_key.lower() in user_answer.lower():
                    st.session_state[f"{step_key}_answered"] = True
                    st.session_state[f"{step_key}_correct"] = True
                    record_system.record_answer(step_key, user_answer, answer, True)
                else:
                    st.session_state[f"{step_key}_answered"] = True
                    st.session_state[f"{step_key}_correct"] = False
                    record_system.record_answer(step_key, user_answer, answer, False)
            else:
                st.warning("请输入你的答案！")
                st.session_state[f"{step_key}_answered"] = False
    
    with col2:
        if st.button("💡 显示答案", key=f"{step_key}_show"):
            st.session_state[f"{step_key}_answered"] = True
            st.session_state[f"{step_key}_correct"] = False
            st.session_state[f"{step_key}_shown"] = True
    
    # 显示反馈
    if st.session_state[f"{step_key}_answered"]:
        if st.session_state[f"{step_key}_correct"]:
            st.success("✅ 回答正确！很棒！")
            attempts = st.session_state[f"{step_key}_attempts"]
            score = record_system.score_weights.get(step_key, 10)
            if attempts == 1:
                st.success(f"🏆 获得满分：{score} 分！")
            else:
                earned = st.session_state.scores.get(step_key, 0)
                st.info(f"📊 得分：{earned} 分（第 {attempts} 次尝试）")
            st.markdown(f"**正确答案：** {answer}")
            return True
        else:
            if st.session_state[f"{step_key}_shown"]:
                st.warning("📖 这是正确答案，请学习参考。")
            else:
                st.error("❌ 不太对，让我们一起回顾一下。")
            st.markdown(f"**正确答案：** {answer}")
            return False
    
    return None


def show_learned_content(module_name, results, record_system):
    """显示学习内容"""
    
    if module_name == "axial":
        st.subheader("📊 轴向拉压计算结果")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("轴向应力 σ", f"{results['stresses']['axial']/1e6:.4f} MPa")
        with col2:
            st.metric("变形 ΔL", f"{results['F_x'] * results['L'] / (71e9 * results['geometry']['A']) * 1000:.4f} mm")
        with col3:
            st.metric("截面积 A", f"{results['geometry']['A']*1e6:.2f} mm²")
        st.caption("公式：σ = N/A，ΔL = N·L/(E·A)")
        st.info("💡 轴向应力在截面上均匀分布。")
        
        axial_contour = draw_axial_contour(results['d'], results['stresses']['axial'])
        st.pyplot(axial_contour)
        plt.close(axial_contour)
        
    elif module_name == "torsion":
        st.subheader("📊 扭转计算结果")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("最大切应力 τ", f"{results['stresses']['torsion']/1e6:.4f} MPa")
        with col2:
            st.metric("扭转角 θ", f"{results['T'] * results['L'] / (27e9 * results['geometry']['I_p']) * 180/np.pi:.2f}°")
        with col3:
            st.metric("极惯性矩 I_p", f"{results['geometry']['I_p']*1e8:.2f} cm⁴")
        st.caption("公式：τ = T·r/I_p，θ = T·L/(G·I_p)")
        st.info("💡 切应力沿半径线性分布，中心为零，表面最大。")
        
        torsion_contour = draw_torsion_contour(results['d'], results['stresses']['torsion'])
        st.pyplot(torsion_contour)
        plt.close(torsion_contour)
        
    elif module_name == "bending":
        st.subheader("📊 弯曲计算结果")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("最大弯曲应力 σ", f"{results['stresses']['bending']/1e6:.4f} MPa")
        with col2:
            st.metric("端部挠度 δ", f"{results['stiffness']['delta']*1000:.4f} mm")
        with col3:
            st.metric("合成弯矩 M", f"{results['M']:.2f} N·m")
        st.caption("公式：σ = M·y/I，δ = F·L³/(3EI)")
        st.info("💡 弯曲应力沿截面线性分布，中性轴处为零。")
        
        bending_contour = draw_bending_contour(results['d'], results['M'], results['geometry']['I'])
        st.pyplot(bending_contour)
        plt.close(bending_contour)
        
    elif module_name == "combined":
        st.subheader("📊 组合变形计算结果")
        col1, col2 = st.columns(2)
        with col1:
            st.metric("总正应力 σ_x", f"{results['stresses']['combined']/1e6:.4f} MPa")
        with col2:
            st.metric("切应力 τ_xy", f"{results['stresses']['shear']/1e6:.4f} MPa")
        st.caption("公式：σ_x = σ_axial + σ_bending，τ_xy = τ_torsion")
        st.info("💡 组合应力使用叠加原理（线弹性、小变形）。")
        
        combined_contour = draw_combined_contour(results['d'], results['stresses']['axial'], results['M'], results['geometry']['I'])
        st.pyplot(combined_contour)
        plt.close(combined_contour)
        
    elif module_name == "principal":
        st.subheader("📊 主应力计算结果")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("σ₁", f"{results['principal']['sigma1']/1e6:.4f} MPa")
        with col2:
            st.metric("σ₂", f"{results['principal']['sigma2']/1e6:.4f} MPa")
        with col3:
            st.metric("σ₃", f"{results['principal']['sigma3']/1e6:.4f} MPa")
        st.caption("公式：σ₁,₃ = (σ_x ± √(σ_x² + 4τ_xy²))/2")
        
        mohr_fig = draw_mohr_circle(
            results['stresses']['combined'],
            results['stresses']['shear'],
            results['strength_theories']['allow']
        )
        st.pyplot(mohr_fig)
        plt.close(mohr_fig)
        
    elif module_name == "strength":
        st.subheader("📊 四种强度理论对比")
        df = pd.DataFrame({
            "理论名称": ["最大拉应力理论", "最大拉应变理论", "最大切应力理论", "畸变能理论"],
            "相当应力 (MPa)": [
                f"{results['strength_theories']['r1']/1e6:.4f}",
                f"{results['strength_theories']['r2']/1e6:.4f}",
                f"{results['strength_theories']['r3']/1e6:.4f}",
                f"{results['strength_theories']['r4']/1e6:.4f}",
            ],
            "安全系数": [
                f"{results['safety_factors']['最大拉应力理论']:.2f}",
                f"{results['safety_factors']['最大拉应变理论']:.2f}",
                f"{results['safety_factors']['最大切应力理论']:.2f}",
                f"{results['safety_factors']['畸变能理论']:.2f}",
            ],
            "状态": [
                "✅ 安全" if results['safety_factors']['最大拉应力理论'] >= results['n'] else "❌ 危险",
                "✅ 安全" if results['safety_factors']['最大拉应变理论'] >= results['n'] else "❌ 危险",
                "✅ 安全" if results['safety_factors']['最大切应力理论'] >= results['n'] else "❌ 危险",
                "✅ 安全" if results['safety_factors']['畸变能理论'] >= results['n'] else "❌ 危险",
            ]
        })
        st.dataframe(df, use_container_width=True)
        st.info("💡 畸变能理论（von Mises）最适用于铝合金等塑性材料。")


# ==================== 学生仪表盘 ====================

def show_student_dashboard(record_system):
    """显示学生学习仪表盘"""
    
    st.markdown("## 📊 学生学习仪表盘")
    
    if not st.session_state.score_calculated:
        st.info("完成学习模块后查看你的得分！")
        return
    
    # 总体统计
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("🎯 总分", f"{st.session_state.total_score}/100")
    with col2:
        completed = len(st.session_state.completed_modules)
        total = len(record_system.score_weights)
        st.metric("📚 已完成模块", f"{completed}/{total}")
    with col3:
        grade, comment = record_system.get_grade(st.session_state.total_score)
        st.metric("📝 等级", f"{grade}")
    with col4:
        st.metric("💪 尝试次数", f"{sum(st.session_state.attempts.values())}")
    
    # 进度条
    progress = len(st.session_state.completed_modules) / len(record_system.score_weights)
    st.progress(progress, text=record_system.get_progress_message(
        len(st.session_state.completed_modules), 
        len(record_system.score_weights)
    ))
    
    st.divider()
    
    # 模块得分表
    st.markdown("### 📋 各模块得分详情")
    
    module_names = {
        "simplification": "模型简化",
        "axial": "轴向拉压",
        "torsion": "扭转",
        "bending": "弯曲",
        "combined": "组合变形",
        "principal": "主应力",
        "strength": "强度理论",
        "stiffness": "刚度校核",
        "buckling": "压杆稳定"
    }
    
    data = []
    for key, name in module_names.items():
        score = st.session_state.scores.get(key, 0)
        max_score = record_system.score_weights.get(key, 10)
        attempts = st.session_state.attempts.get(key, 0)
        completed = key in st.session_state.completed_modules
        data.append({
            "模块": name,
            "得分": f"{score}/{max_score}",
            "尝试次数": attempts,
            "状态": "✅ 已完成" if completed else "⏳ 待完成"
        })
    
    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)
    
    st.divider()
    
    # 学习记录
    if st.button("📥 保存学习记录", type="primary"):
        record_system.save_record(st.session_state.student_id)
        st.success(f"✅ 学习记录已保存，学号：{st.session_state.student_id}")
    
    # 导出记录
    st.markdown("### 📤 导出记录")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("导出为 CSV"):
            try:
                df_records = pd.DataFrame([{
                    "student_id": st.session_state.student_id,
                    "session_start": st.session_state.session_start,
                    "total_score": st.session_state.total_score,
                    "completed_modules": len(st.session_state.completed_modules),
                    "module_scores": json.dumps(dict(st.session_state.scores)),
                    "module_attempts": json.dumps(dict(st.session_state.attempts))
                }])
                csv = df_records.to_csv(index=False)
                st.download_button(
                    label="⬇️ 下载 CSV",
                    data=csv,
                    file_name=f"student_record_{st.session_state.student_id}.csv",
                    mime="text/csv"
                )
            except Exception as e:
                st.error(f"导出出错：{e}")
    
    with col2:
        if st.button("🔄 重置进度"):
            for key in list(st.session_state.keys()):
                if key in ["scores", "answers", "attempts", "completed_modules", "score_calculated", "total_score"]:
                    del st.session_state[key]
            st.rerun()


# ==================== 主程序 ====================

def main():
    st.title("🤖 综合工程问题（协作机器人悬臂式大臂）")
    st.markdown("### 驱动《材料力学》教学（西电）")
    st.markdown("交互式引导学习 | 评分系统 | 进度追踪")
    st.markdown("---")
    
    # ========== 初始化记录系统 ==========
    record_system = StudentRecordSystem()
    
    # ========== 侧边栏：参数设置 ==========
    with st.sidebar:
        st.header("📐 工程参数设置")
        
        st.subheader("几何参数")
        L = st.number_input("大臂长度 L (m)", value=0.5, step=0.1, min_value=0.1, max_value=3.0)
        d = st.number_input("圆截面直径 d (mm)", value=60, step=5, min_value=20, max_value=200) / 1000
        
        st.subheader("材料参数")
        sigma_y = st.number_input("屈服强度 σ_y (MPa)", value=505, step=10, min_value=200, max_value=1000)
        n = st.number_input("安全系数 n", value=2.0, step=0.1, min_value=1.0, max_value=5.0)
        
        st.subheader("载荷参数")
        F_x = st.number_input("轴向力 F_x (N)", value=200, step=50, min_value=-1000, max_value=1000)
        T = st.number_input("扭矩 T (N·m)", value=50, step=10, min_value=0, max_value=500)
        F_z = st.number_input("竖向力 F_z (N)", value=800, step=100, min_value=0, max_value=5000)
        F_y = st.number_input("侧向力 F_y (N)", value=300, step=50, min_value=0, max_value=2000)
        
        st.markdown("---")
        
        st.subheader("👤 学生信息")
        student_id = st.text_input("学号", value="20240001")
        record_system.initialize_session(student_id)
        
        st.markdown("---")
        
        # 在侧边栏显示当前得分
        if st.session_state.score_calculated:
            st.metric("📊 当前总分", f"{st.session_state.total_score}/100")
            grade, _ = record_system.get_grade(st.session_state.total_score)
            st.metric("📝 等级", grade)
        
        st.markdown("---")
        calculate_btn = st.button("🚀 开始交互式学习", type="primary", use_container_width=True)
    
    # ========== 主体内容 ==========
    if calculate_btn:
        # 执行计算
        results = calculate_mechanics(L, d, F_x, T, F_z, F_y, sigma_y, n)
        
        # 创建标签页
        tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
            "🤖 机器人模型", "📐 引导学习", "📊 基本变形", 
            "🎨 应力云图", "💪 强度校核", "📏 刚度校核", 
            "⚖️ 稳定性校核", "📈 学习仪表盘"
        ])
        
        # ===== Tab1: 机器人模型 =====
        with tab1:
            col1, col2 = st.columns(2)
            with col1:
                st.subheader("六轴协作机器人")
                robot_fig = draw_robot_3d()
                st.pyplot(robot_fig)
                plt.close(robot_fig)
                st.info("六轴协作机器人：6个旋转关节，大臂是关键受力部件")
                
                st.subheader("机器人关节结构")
                st.markdown("""
                - **J1：** 基座旋转（腰部）
                - **J2：** 肩关节
                - **J3：** 肘关节
                - **J4：** 腕关节1（滚动）
                - **J5：** 腕关节2（俯仰）
                - **J6：** 腕关节3（偏航）
                """)
            
            with col2:
                st.subheader("模型简化")
                simplify_fig = draw_model_simplification(L, d)
                st.pyplot(simplify_fig)
                plt.close(simplify_fig)
                st.success("""
                **简化步骤：**
                1. 大臂 → 悬臂梁
                2. 固定端 → 肩关节
                3. 自由端 → 肘关节
                4. 载荷 → F_x, F_y, F_z, T
                5. 圆截面 → d = 60mm
                """)
        
        # ===== Tab2: 引导学习 =====
        with tab2:
            st.subheader("📐 交互式引导学习")
            st.markdown("""
            **说明：** 每个模块先阅读问题、思考答案，然后输入提交，会立即得到反馈和得分！
            """)
            st.markdown("---")
            
            # 学习步骤1：模型简化
            st.markdown("### 🔧 第1步：模型简化")
            st.markdown("**背景：** 大臂是复杂结构，为了力学分析需要简化为基本模型。")
            
            simplified = show_learning_step(
                "simplification",
                "模型简化问题",
                "大臂可以用什么最简单的力学模型来代表？",
                "想想大臂的形状（长而细）、边界条件（一端固定）、受力特点",
                "一端固定的悬臂梁（固定端在肩关节，自由端在肘关节）",
                "悬臂",
                record_system
            )
            
            if simplified is True:
                st.markdown("---")
                st.markdown("""
                **📚 为什么是悬臂梁？**
                - 大臂固定在肩关节 → **固定端**
                - 大臂在肘关节处自由 → **自由端**
                - 载荷作用在自由端 → **集中载荷**
                - 大臂长而细 → **适用梁理论**
                """)
            
            st.markdown("---")
            
            # 学习步骤2：轴向拉压
            st.markdown("### 📊 第2步：轴向拉压")
            st.markdown("**概念：** 当力沿杆件轴线方向作用时，产生轴向应力，应力在截面上均匀分布。")
            
            axial_learned = show_learning_step(
                "axial",
                "轴向应力问题",
                "轴向应力的公式是什么？应力分布是什么样的？",
                "想想应力的定义（力除以面积）",
                "σ = N/A，应力在截面上均匀分布",
                "均匀",
                record_system
            )
            
            if axial_learned is True:
                show_learned_content("axial", results, record_system)
            
            st.markdown("---")
            
            # 学习步骤3：扭转
            st.markdown("### 🔄 第3步：扭转")
            st.markdown("**概念：** 当扭矩作用于圆轴时，产生切应力，切应力沿半径变化。")
            
            torsion_learned = show_learning_step(
                "torsion",
                "扭转问题",
                "扭转切应力在截面上如何分布？",
                "想想切应力与半径的关系（τ ∝ r）",
                "τ = T·r/I_p，切应力沿半径线性分布",
                "线性",
                record_system
            )
            
            if torsion_learned is True:
                show_learned_content("torsion", results, record_system)
            
            st.markdown("---")
            
            # 学习步骤4：弯曲
            st.markdown("### 📈 第4步：弯曲")
            st.markdown("**概念：** 梁弯曲时，弯曲应力沿截面线性分布。")
            
            bending_learned = show_learning_step(
                "bending",
                "弯曲问题",
                "弯曲应力在梁截面中什么地方为零？",
                "想想中性轴的概念",
                "在中性轴处（截面中心）",
                "中性",
                record_system
            )
            
            if bending_learned is True:
                show_learned_content("bending", results, record_system)
            
            st.markdown("---")
            
            # 学习步骤5：组合变形
            st.markdown("### 🔗 第5步：组合变形")
            st.markdown("**概念：** 实际工程中，多种载荷同时作用。")
            
            combined_learned = show_learning_step(
                "combined",
                "组合变形问题",
                "多种载荷同时作用时，如何计算总应力？",
                "想想叠加原理",
                "叠加原理：σ_total = σ_axial + σ_bending，τ_total = τ_torsion",
                "叠加",
                record_system
            )
            
            if combined_learned is True:
                show_learned_content("combined", results, record_system)
            
            st.markdown("---")
            
            # 学习步骤6：主应力
            st.markdown("### 🎯 第6步：主应力")
            st.markdown("**概念：** 主应力是某一点的最大和最小正应力。")
            
            principal_learned = show_learning_step(
                "principal",
                "主应力问题",
                "主应力代表什么？",
                "想想 σ₁ 和 σ₃ 的含义",
                "某一点的最大和最小正应力",
                "最大",
                record_system
            )
            
            if principal_learned is True:
                show_learned_content("principal", results, record_system)
            
            st.markdown("---")
            
            # 学习步骤7：强度理论
            st.markdown("### 💪 第7步：强度理论")
            st.markdown("**概念：** 对于铝合金等塑性材料，使用畸变能理论（von Mises）。")
            
            strength_learned = show_learning_step(
                "strength",
                "强度理论问题",
                "对于铝合金等塑性材料，最适用哪种强度理论？",
                "想想畸变能的概念",
                "第四强度理论（畸变能理论 / von Mises）",
                "第四",
                record_system
            )
            
            if strength_learned is True:
                show_learned_content("strength", results, record_system)
            
            st.markdown("---")
            
            # 学习步骤8：刚度校核
            st.markdown("### 📏 第8步：刚度校核")
            st.markdown("**概念：** 刚度是抵抗变形的能力，过大的挠度会影响定位精度。")
            
            stiffness_learned = show_learning_step(
                "stiffness",
                "刚度问题",
                "悬臂梁端部受集中力的挠度公式是什么？",
                "想想梁的挠度公式",
                "δ = F·L³/(3EI)",
                "L³",
                record_system
            )
            
            if stiffness_learned is True:
                st.subheader("📏 刚度校核结果")
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("端部挠度 δ", f"{results['stiffness']['delta']*1000:.4f} mm")
                with col2:
                    st.metric("许用挠度 [δ]", f"{results['stiffness']['delta_allow']*1000:.3f} mm")
                if results['stiffness']['safe']:
                    st.success("✅ 刚度条件满足！")
                else:
                    st.error("❌ 刚度条件不满足！")
                st.subheader("挠曲线")
                deflect_fig = draw_deflection_curve(L, results['stiffness']['delta'], results['stiffness']['delta_allow'])
                st.pyplot(deflect_fig)
                plt.close(deflect_fig)
            
            st.markdown("---")
            
            # 学习步骤9：压杆稳定
            st.markdown("### ⚖️ 第9步：压杆稳定")
            st.markdown("**概念：** 细长杆在达到屈服强度之前可能发生失稳。")
            
            buckling_learned = show_learning_step(
                "buckling",
                "压杆稳定问题",
                "欧拉临界力的计算公式是什么？",
                "想想影响压杆稳定的因素",
                "P_cr = π²EI/(μL)²",
                "π²",
                record_system
            )
            
            if buckling_learned is True:
                st.subheader("⚖️ 稳定性校核结果")
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("长细比 λ", f"{results['stability']['lambda']:.2f}")
                with col2:
                    st.metric("临界柔度 λ_p", f"{results['stability']['lambda_p']:.2f}")
                st.info(results['stability']['msg'])
                if results['stability']['safe']:
                    st.success("✅ 不会发生弹性失稳")
                else:
                    st.warning("⚠️ 细长杆，需注意稳定性！")
                st.subheader("失稳模态")
                buckling_fig = draw_buckling_mode(L)
                st.pyplot(buckling_fig)
                plt.close(buckling_fig)
            
            # 显示总得分
            st.markdown("---")
            st.markdown("### 🏆 学习完成！")
            if st.session_state.score_calculated:
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("总分", f"{st.session_state.total_score}/100")
                    grade, comment = record_system.get_grade(st.session_state.total_score)
                    st.metric("等级", grade)
                with col2:
                    st.info(comment)
        
        # ===== Tab3: 基本变形 =====
        with tab3:
            st.subheader("📊 基本变形分析")
            
            st.markdown("### 1. 轴向拉压")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("轴向应力 σ", f"{results['stresses']['axial']/1e6:.4f} MPa")
                st.metric("变形 ΔL", f"{results['F_x'] * L / (71e9 * results['geometry']['A']) * 1000:.4f} mm")
            with col2:
                st.caption("公式：σ = N/A，ΔL = N·L/(E·A)")
                axial_contour = draw_axial_contour(d, results['stresses']['axial'])
                st.pyplot(axial_contour)
                plt.close(axial_contour)
            
            st.divider()
            
            st.markdown("### 2. 扭转")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("最大切应力 τ", f"{results['stresses']['torsion']/1e6:.4f} MPa")
                st.metric("扭转角 θ", f"{T * L / (27e9 * results['geometry']['I_p']) * 180/np.pi:.2f}°")
            with col2:
                st.caption("公式：τ = T·r/I_p，θ = T·L/(G·I_p)")
                torsion_contour = draw_torsion_contour(d, results['stresses']['torsion'])
                st.pyplot(torsion_contour)
                plt.close(torsion_contour)
            
            st.divider()
            
            st.markdown("### 3. 弯曲")
            col1, col2 = st.columns(2)
            with col1:
                st.metric("最大弯曲应力 σ", f"{results['stresses']['bending']/1e6:.4f} MPa")
                st.metric("端部挠度 δ", f"{results['stiffness']['delta']*1000:.4f} mm")
            with col2:
                st.caption("公式：σ = M·y/I，δ = F·L³/(3EI)")
                bending_contour = draw_bending_contour(d, results['M'], results['geometry']['I'])
                st.pyplot(bending_contour)
                plt.close(bending_contour)
        
        # ===== Tab4: 应力云图 =====
        with tab4:
            st.subheader("🎨 应力分布云图")
            
            contour_fig = draw_stress_contour(
                results['d'], 
                results['stresses']['combined'], 
                results['stresses']['shear']
            )
            st.pyplot(contour_fig)
            plt.close(contour_fig)
            st.caption("左图：正应力 σ_x 分布 | 右图：相当应力 σ_r4 分布")
        
        # ===== Tab5: 强度校核 =====
        with tab5:
            st.subheader("💪 四种强度理论对比")
            
            sigma_r_values = [
                results['strength_theories']['r1']/1e6,
                results['strength_theories']['r2']/1e6,
                results['strength_theories']['r3']/1e6,
                results['strength_theories']['r4']/1e6,
            ]
            safety_vals = [
                results['safety_factors']['最大拉应力理论'],
                results['safety_factors']['最大拉应变理论'],
                results['safety_factors']['最大切应力理论'],
                results['safety_factors']['畸变能理论'],
            ]
            
            df = pd.DataFrame({
                "理论名称": ["最大拉应力理论", "最大拉应变理论", "最大切应力理论", "畸变能理论"],
                "相当应力 (MPa)": [f"{v:.4f}" for v in sigma_r_values],
                "安全系数": [f"{v:.2f}" for v in safety_vals],
                "状态": ["✅ 安全" if v >= n else "❌ 危险" for v in safety_vals]
            })
            st.dataframe(df, use_container_width=True)
            
            st.divider()
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("屈服强度 σ_y", f"{sigma_y:.0f} MPa")
                st.metric("许用应力 [σ]", f"{results['strength_theories']['allow']/1e6:.1f} MPa")
            with col2:
                st.metric("畸变能应力", f"{results['strength_theories']['r4']/1e6:.4f} MPa")
                if results['strength_safe']:
                    st.success("✅ 强度满足要求！")
                else:
                    st.error("❌ 强度不满足！")
            
            st.subheader("莫尔圆")
            mohr_fig = draw_mohr_circle(
                results['stresses']['combined'],
                results['stresses']['shear'],
                results['strength_theories']['allow']
            )
            st.pyplot(mohr_fig)
            plt.close(mohr_fig)
        
        # ===== Tab6: 刚度校核 =====
        with tab6:
            st.subheader("📏 刚度校核")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("端部挠度 δ", f"{results['stiffness']['delta']*1000:.4f} mm")
            with col2:
                st.metric("许用挠度 [δ]", f"{results['stiffness']['delta_allow']*1000:.3f} mm")
            with col3:
                if results['stiffness']['safe']:
                    st.metric("状态", "✅ 通过")
                else:
                    st.metric("状态", "❌ 不通过")
            
            st.subheader("挠曲线")
            deflect_fig = draw_deflection_curve(
                results['L'],
                results['stiffness']['delta'],
                results['stiffness']['delta_allow']
            )
            st.pyplot(deflect_fig)
            plt.close(deflect_fig)
        
        # ===== Tab7: 稳定性校核 =====
        with tab7:
            st.subheader("⚖️ 压杆稳定性校核")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("长细比 λ", f"{results['stability']['lambda']:.2f}")
            with col2:
                st.metric("临界柔度 λ_p", f"{results['stability']['lambda_p']:.2f}")
            with col3:
                if results['stability']['safe']:
                    st.metric("类型", "短粗杆 ✅")
                else:
                    st.metric("类型", "细长杆 ⚠️")
            
            st.info(results['stability']['msg'])
            
            st.subheader("失稳模态")
            buckling_fig = draw_buckling_mode(results['L'])
            st.pyplot(buckling_fig)
            plt.close(buckling_fig)
        
        # ===== Tab8: 仪表盘 =====
        with tab8:
            show_student_dashboard(record_system)
        
        st.sidebar.success(f"👤 学号：{student_id} | 得分：{st.session_state.total_score}/100")
    
    else:
        # 欢迎界面
        st.info("👈 在左侧设置工程参数，然后点击「开始交互式学习」")
        
        col1, col2 = st.columns(2)
        with col1:
            robot_fig = draw_robot_3d()
            st.pyplot(robot_fig)
            plt.close(robot_fig)
        with col2:
            simplify_fig = draw_model_simplification(0.5, 0.06)
            st.pyplot(simplify_fig)
            plt.close(simplify_fig)
        
        st.markdown("""
        ---
        ### 🎯 交互式学习与评分功能
        
        | 功能 | 说明 |
        |------|------|
        | 🤖 机器人模型 | 六轴协作机器人可视化 |
        | 📐 引导学习 | 9个学习步骤，每题计分 |
        | 📊 基本变形 | 轴向拉压、扭转、弯曲分析 |
        | 🎨 应力云图 | 4种应力分布可视化 |
        | 💪 强度校核 | 四种强度理论 + 莫尔圆 |
        | 📏 刚度校核 | 挠度分析 |
        | ⚖️ 稳定性校核 | 压杆稳定分析 |
        | 📈 学习仪表盘 | 得分追踪 + 进度监控 |
        
        **评分规则：**
        - 每个模块10分（共100分）
        - 第一次回答正确：满分
        - 后续尝试：部分得分
        - 最终等级：A (90+)、B (80+)、C (70+)、D (60+)、F (<60)
        """)
    
    st.markdown("---")
    st.caption("综合工程问题（协作机器人悬臂式大臂）驱动《材料力学》教学（西电）")


if __name__ == "__main__":
    main()