# goal_planner_main.py
# A single-screen, paginated, time-based goal planner with a consistent layout.
# Version: 14.1

import sys
import os
import json
from datetime import datetime
import math

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QDialog, QLineEdit, QColorDialog, QSpinBox,
    QMessageBox, QComboBox
)
from PyQt5.QtGui import QPainter, QColor, QBrush, QFont
from PyQt5.QtCore import Qt, QRectF

# --- CONFIGURATION ---
CONFIG_FILE = 'goals_data.json'
APP_VERSION = "14.1"
GOALS_PER_PAGE = 3
GOAL_WIDGET_HEIGHT = 280

# ==============================================================================
# 1. HELPER WIDGETS AND DIALOGS
# ==============================================================================

class ProgressGridWidget(QWidget):
    """A widget that draws a grid of blocks representing time spent."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(120)
        self.total_blocks = 1
        self.filled_blocks = 0
        self.color = QColor("#333333")
        self.grid_size = (10, 5)

    def set_data(self, invested_minutes, target_hours, time_per_block, color):
        """Calculates total and filled blocks based on goal data."""
        if target_hours > 0 and time_per_block > 0:
            blocks_per_hour = 60 / time_per_block
            self.total_blocks = int(target_hours * blocks_per_hour)
        else:
            self.total_blocks = 4
        
        if time_per_block > 0:
            self.filled_blocks = int(invested_minutes / time_per_block)
        else:
            self.filled_blocks = 0
            
        self.color = QColor(color)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        spacing = 4
        
        num_sections = math.ceil(self.total_blocks / (self.grid_size[0] * self.grid_size[1])) or 1
        section_width = (self.width() - (spacing * (num_sections - 1))) / num_sections

        empty_color = QColor("#282828")

        for i in range(self.total_blocks):
            section_index = i // 50
            index_in_section = i % 50
            
            row, col = divmod(index_in_section, self.grid_size[0])
            
            current_section_offset = section_index * (section_width + spacing)
            
            block_width = (section_width - (self.grid_size[0] + 1) * spacing) / self.grid_size[0]
            block_height = (self.height() - (self.grid_size[1] + 1) * spacing) / self.grid_size[1]

            rect = QRectF(
                current_section_offset + spacing + col * (block_width + spacing),
                spacing + row * (block_height + spacing),
                block_width,
                block_height
            )

            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(self.color if i < self.filled_blocks else empty_color))
            painter.drawRoundedRect(rect, 2, 2)

class AddGoalDialog(QDialog):
    """A dialog to create or edit a goal's properties."""
    def __init__(self, parent=None, goal_data=None):
        super().__init__(parent)
        self.goal_data = goal_data
        is_editing = goal_data is not None
        
        self.setWindowTitle("Edit Goal" if is_editing else "Create New Goal")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        layout.addWidget(QLabel("Goal Title:"))
        self.title_edit = QLineEdit()
        layout.addWidget(self.title_edit)

        layout.addWidget(QLabel("Reason:"))
        self.reason_edit = QLineEdit()
        layout.addWidget(self.reason_edit)

        h_layout = QHBoxLayout()
        v_layout_hours = QVBoxLayout()
        v_layout_hours.addWidget(QLabel("Target Hours:"))
        self.target_hours_spin = QSpinBox()
        self.target_hours_spin.setRange(0, 9999)
        v_layout_hours.addWidget(self.target_hours_spin)
        h_layout.addLayout(v_layout_hours)

        v_layout_priority = QVBoxLayout()
        v_layout_priority.addWidget(QLabel("Priority:"))
        self.priority_spin = QSpinBox()
        self.priority_spin.setRange(1, 99)
        v_layout_priority.addWidget(self.priority_spin)
        h_layout.addLayout(v_layout_priority)
        layout.addLayout(h_layout)

        v_layout_time_block = QVBoxLayout()
        v_layout_time_block.addWidget(QLabel("Mins per Block:"))
        self.time_block_combo = QComboBox()
        self.factors_of_60 = ['1', '2', '3', '4', '5', '6', '10', '12', '15', '20', '30']
        self.time_block_combo.addItems(self.factors_of_60)
        v_layout_time_block.addWidget(self.time_block_combo)
        layout.addLayout(v_layout_time_block)
        
        layout.addWidget(QLabel("Theme Color:"))
        self.color_button = QPushButton("Choose Color")
        self.selected_color = QColor("#FFFF00")
        self.color_button.clicked.connect(self.choose_color)
        layout.addWidget(self.color_button)

        self.save_button = QPushButton("Save Goal")
        self.save_button.setObjectName("SuccessButton")
        self.save_button.clicked.connect(self.save_and_accept)
        layout.addWidget(self.save_button)

        if is_editing:
            self.title_edit.setText(goal_data.get("goal_title", ""))
            self.reason_edit.setText(goal_data.get("reason", ""))
            self.target_hours_spin.setValue(goal_data.get("target_hours", 100))
            self.priority_spin.setValue(goal_data.get("priority", 1))
            self.selected_color = QColor(goal_data.get("theme_color", "#FFFF00"))
            current_block_time = str(goal_data.get('time_per_block', 15))
            self.time_block_combo.setCurrentText(current_block_time)
        else:
            self.time_block_combo.setCurrentText('15')

        self.update_color_button_style()

    def choose_color(self):
        color = QColorDialog.getColor(self.selected_color, self)
        if color.isValid():
            self.selected_color = color
            self.update_color_button_style()
    
    def update_color_button_style(self):
        text_color = "#000000" if self.selected_color.lightnessF() > 0.5 else "#FFFFFF"
        self.color_button.setStyleSheet(f"background-color: {self.selected_color.name()}; color: {text_color};")

    def save_and_accept(self):
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "Input Error", "Goal title cannot be empty.")
            return
        
        if self.goal_data is None:
            self.goal_data = {
                "invested_time_minutes": 0,
                "start_date": datetime.now().strftime("%d/%m/%Y")
            }

        self.goal_data.update({
            "goal_title": title,
            "reason": self.reason_edit.text().strip(),
            "priority": self.priority_spin.value(),
            "target_hours": self.target_hours_spin.value(),
            "theme_color": self.selected_color.name(),
            "time_per_block": int(self.time_block_combo.currentText()),
            "target_date": "30/10/2025" 
        })
        self.accept()

# ==============================================================================
# 2. THE GOAL WIDGET
# ==============================================================================

class GoalWidget(QFrame):
    """A self-contained widget that displays all information for a single goal."""
    def __init__(self, goal_data, goal_index, parent_window):
        super().__init__()
        self.goal_data = goal_data
        self.goal_index = goal_index
        self.parent_window = parent_window
        
        self.setObjectName("GoalCard")
        self.setFixedHeight(GOAL_WIDGET_HEIGHT)
        self.init_ui()
        self.update_styles()

    def init_ui(self):
        # The main GoalCard now only acts as the colored border frame.
        # We give it margins to make the "border" visible.
        main_layout = QHBoxLayout(self)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(2, 2, 2, 2) # This 2px margin creates the border effect

        # NEW: This container will hold all content and have the black background.
        inner_container = QWidget()
        inner_container.setObjectName("InnerContainer")
        main_layout.addWidget(inner_container)

        # The layout for the black container. All original widgets go in here.
        inner_layout = QHBoxLayout(inner_container)
        inner_layout.setSpacing(0)
        inner_layout.setContentsMargins(0, 0, 0, 0)

        # 1. The left-side number label
        self.index_label = QLabel(str(self.goal_data.get("priority", "")))
        self.index_label.setObjectName("IndexLabel")
        # The height must account for the parent's new margins (2px top + 2px bottom)
        self.index_label.setFixedSize(90, GOAL_WIDGET_HEIGHT - 4)
        self.index_label.setAlignment(Qt.AlignCenter)
        inner_layout.addWidget(self.index_label) # Add to inner_layout

        # 2. The main content pane for everything on the right
        content_pane = QWidget()
        inner_layout.addWidget(content_pane, 1) # Add to inner_layout

        # The rest of the method is the same as the corrected version from before
        pane_main_layout = QHBoxLayout(content_pane)
        pane_main_layout.setSpacing(15)
        pane_main_layout.setContentsMargins(15, 10, 10, 10)

        # -- Left Side of the Content Pane (Info) --
        left_column_layout = QVBoxLayout()
        invested_value = self.format_minutes(self.goal_data.get("invested_time_minutes", 0))
        target_hours = self.goal_data.get("target_hours", 0)
        if target_hours > 0:
            invested_value += f" / {target_hours}h"
        header_layout = QHBoxLayout()
        self.start_date_label = self.create_info_box("Start Date", self.goal_data.get("start_date", "N/A"))
        self.invested_label = self.create_info_box("Invested", invested_value)
        self.target_date_label = self.create_info_box("Target Date", self.goal_data.get("target_date", "N/A"))
        header_layout.addWidget(self.start_date_label)
        header_layout.addWidget(self.invested_label)
        header_layout.addWidget(self.target_date_label)
        left_column_layout.addLayout(header_layout)
        core_layout = QHBoxLayout()
        title_reason_layout = QVBoxLayout()
        self.title_label = QLabel(self.goal_data.get("goal_title", "No Goal Set"))
        self.title_label.setObjectName("GoalTitle")
        self.reason_label = QLabel(self.goal_data.get('reason', 'N/A'))
        self.reason_label.setObjectName("ReasonLabel")
        title_reason_layout.addWidget(self.title_label)
        title_reason_layout.addWidget(self.reason_label)
        title_reason_layout.addStretch()
        self.priority_label = QLabel(f"Priority {self.goal_data.get('priority', 'N/A')}")
        self.priority_label.setObjectName("PriorityLabel")
        self.priority_label.setAlignment(Qt.AlignCenter)
        core_layout.addLayout(title_reason_layout, 2)
        core_layout.addWidget(self.priority_label, 1)
        left_column_layout.addLayout(core_layout)

        # -- Right Side of the Content Pane (Grid and Buttons) --
        right_column_layout = QVBoxLayout()
        self.progress_grid = ProgressGridWidget()
        self.progress_grid.set_data(
            invested_minutes=self.goal_data.get("invested_time_minutes", 0),
            target_hours=self.goal_data.get("target_hours", 0),
            time_per_block=self.goal_data.get("time_per_block", 15),
            color=self.goal_data.get("theme_color")
        )
        footer_layout = QHBoxLayout()
        footer_layout.addStretch()
        time_per_block = self.goal_data.get("time_per_block", 15)
        log_work_button = QPushButton(f"Log Work (+{time_per_block} min)")
        log_work_button.clicked.connect(lambda: self.parent_window.log_time(self.goal_index))
        edit_goal_button = QPushButton("Edit Goal")
        edit_goal_button.clicked.connect(lambda: self.parent_window.edit_goal(self.goal_index))
        delete_goal_button = QPushButton("Delete Goal")
        delete_goal_button.setObjectName("DangerButton")
        delete_goal_button.clicked.connect(lambda: self.parent_window.delete_goal(self.goal_index))
        footer_layout.addWidget(log_work_button)
        footer_layout.addWidget(edit_goal_button)
        footer_layout.addWidget(delete_goal_button)
        right_column_layout.addWidget(self.progress_grid)
        right_column_layout.addLayout(footer_layout)
        
        pane_main_layout.addLayout(left_column_layout, 1)
        pane_main_layout.addLayout(right_column_layout, 1)

    def create_info_box(self, title, value):
        box = QFrame()
        box.setObjectName("InfoBox")
        layout = QVBoxLayout(box)
        title_label = QLabel(title.upper())
        title_label.setObjectName("InfoBoxTitle")
        value_label = QLabel(value)
        value_label.setObjectName("InfoBoxValue")
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        layout.setContentsMargins(10, 5, 10, 5)
        return box

    def format_minutes(self, minutes):
        hours, mins = divmod(minutes, 60)
        return f"{int(hours)}h {int(mins)}m"

    def update_styles(self):
        color = self.goal_data.get("theme_color", "#333333")
        text_color_on_theme = "#000000" if QColor(color).lightnessF() > 0.5 else "#FFFFFF"
        
        q_color = QColor(color)
        r, g, b = q_color.red(), q_color.green(), q_color.blue()
        bg_color_rgba = f"rgba({r}, {g}, {b}, 0.15)"
        
        priority_text = str(self.goal_data.get("priority", ""))
        index_font_size = "52px" if len(priority_text) >= 2 else "68px"

        self.setStyleSheet(f"""
            #GoalCard {{
                background-color: {color}; /* The card itself is the border color */
                border-radius: 10px;
                margin-bottom: 15px;
            }}
            #InnerContainer {{
                background-color: #000000; /* The inner widget provides the black background */
                border-radius: 8px; /* Slightly smaller radius to fit inside */
            }}
            #IndexLabel {{
                background-color: {color};
                color: {text_color_on_theme};
                font-size: {index_font_size};
                font-weight: bold;
                border-top-left-radius: 8px; /* Match the InnerContainer's radius */
                border-bottom-left-radius: 8px; /* Match the InnerContainer's radius */
            }}
            #GoalTitle {{
                background-color: {color};
                color: {text_color_on_theme};
                font-size: 36px;
                font-weight: bold;
                padding: 10px;
                border-radius: 5px;
            }}
            QLabel {{ color: #FFFFFF; font-size: 14px; }}
            #ReasonLabel {{
                font-size: 22px;
                font-weight: bold;
                color: {color};
                background-color: {bg_color_rgba};
                padding: 8px;
                border-radius: 5px;
                margin-top: 5px;
            }}
            #PriorityLabel {{
                background-color: {color};
                color: {text_color_on_theme};
                font-size: 24px;
                font-weight: bold;
                padding: 8px;
                border-radius: 5px;
            }}
            #InfoBox {{
                background-color: #1A1A1A;
                border: 1px solid #555;
                border-radius: 5px;
            }}
            #InfoBoxTitle {{ color: #888; font-size: 10px; font-weight: bold; }}
            #InfoBoxValue {{
                color: #FFF;
                font-size: 22px;
                font-weight: bold;
            }}
        """)

# ==============================================================================
# 3. MAIN WINDOW
# ==============================================================================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Goal Planner v{APP_VERSION}")
        self.setGeometry(50, 50, 1600, 950)
        self.goals = []
        self.current_page = 0

        self.central_widget = QWidget()
        self.main_layout = QVBoxLayout(self.central_widget)
        self.setCentralWidget(self.central_widget)

        self.load_goals()
        self.refresh_ui()

    def load_goals(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    self.goals = json.load(f)
                    for goal in self.goals:
                        goal.setdefault('time_per_block', 15)
            except (json.JSONDecodeError, FileNotFoundError):
                self.goals = []
        else:
            self.goals = []
    
    def save_goals(self):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.goals, f, indent=4)
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Could not save goals: {e}")

    def refresh_ui(self):
        """Clears and rebuilds the UI, showing the correct page of goals."""
        # --- MODIFIED: Restructure to properly handle layouts and resizing ---
        
        # Clear previous central widget
        old_widget = self.centralWidget()
        if old_widget:
            old_widget.deleteLater()

        # Create new container and layout
        self.central_widget = QWidget()
        self.main_layout = QVBoxLayout(self.central_widget)
        self.setCentralWidget(self.central_widget)

        sorted_goals = sorted(self.goals, key=lambda g: g.get('priority', 99))
        
        start_index = self.current_page * GOALS_PER_PAGE
        end_index = start_index + GOALS_PER_PAGE
        goals_for_page = sorted_goals[start_index:end_index]

        num_goals_on_page = len(goals_for_page)

        for goal_data in goals_for_page:
            original_index = self.goals.index(goal_data)
            goal_widget = GoalWidget(goal_data, original_index, self)
            self.main_layout.addWidget(goal_widget)
        
        # Add a stretch if there are fewer than 3 goals to push them up
        if num_goals_on_page < GOALS_PER_PAGE:
            self.main_layout.addStretch(1)

        bottom_panel_layout = QHBoxLayout()
        
        self.prev_button = QPushButton("< Previous")
        self.prev_button.clicked.connect(self.go_to_previous_page)
        
        self.total_pages = math.ceil(len(self.goals) / GOALS_PER_PAGE) or 1
        self.page_label = QLabel(f"Page {self.current_page + 1} of {self.total_pages}")
        self.page_label.setAlignment(Qt.AlignCenter)
        
        self.next_button = QPushButton("Next >")
        self.next_button.clicked.connect(self.go_to_next_page)

        add_button = QPushButton("+ Add Goal")
        add_button.setFixedSize(150, 40)
        add_button.clicked.connect(self.add_goal)

        bottom_panel_layout.addWidget(self.prev_button)
        bottom_panel_layout.addStretch()
        bottom_panel_layout.addWidget(self.page_label)
        bottom_panel_layout.addStretch()
        bottom_panel_layout.addWidget(self.next_button)
        bottom_panel_layout.addSpacing(50)
        bottom_panel_layout.addWidget(add_button)

        self.main_layout.addLayout(bottom_panel_layout)
        self.update_nav_buttons_state()

    def update_nav_buttons_state(self):
        """Enables/disables navigation buttons based on the current page."""
        self.prev_button.setEnabled(self.current_page > 0)
        self.next_button.setEnabled(self.current_page < self.total_pages - 1)
        
    def go_to_previous_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self.refresh_ui()

    def go_to_next_page(self):
        if self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.refresh_ui()

    def log_time(self, goal_index):
        goal = self.goals[goal_index]
        increment = goal.get('time_per_block', 15)
        goal['invested_time_minutes'] += increment
        self.save_goals()
        self.refresh_ui()

    def add_goal(self):
        dialog = AddGoalDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            self.goals.append(dialog.goal_data)
            self.save_goals()
            self.total_pages = math.ceil(len(self.goals) / GOALS_PER_PAGE) or 1
            self.current_page = self.total_pages - 1
            self.refresh_ui()

    def edit_goal(self, goal_index):
        goal_to_edit = self.goals[goal_index]
        dialog = AddGoalDialog(self, goal_data=goal_to_edit)
        if dialog.exec_() == QDialog.Accepted:
            self.save_goals()
            self.refresh_ui()

    def delete_goal(self, goal_index):
        """Deletes a goal after confirmation."""
        goal = self.goals[goal_index]
        reply = QMessageBox.question(self, 'Confirm Deletion',
            f"Are you sure you want to delete the goal '{goal['goal_title']}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)

        if reply == QMessageBox.Yes:
            self.goals.pop(goal_index)
            self.save_goals()
            self.total_pages = math.ceil(len(self.goals) / GOALS_PER_PAGE) or 1
            if self.current_page >= self.total_pages:
                self.current_page = self.total_pages - 1
            self.refresh_ui()

# ==============================================================================
# 4. APPLICATION LAUNCH
# ==============================================================================

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyleSheet("""
        QMainWindow, QDialog {
            background-color: #000000;
        }
        QPushButton, QComboBox {
            background-color: #333;
            color: #FFF;
            border: 1px solid #555;
            border-radius: 5px;
            font-size: 14px;
            font-weight: bold;
            padding: 8px 16px;
        }
        QPushButton:hover, QComboBox:hover { background-color: #444; }
        QPushButton:disabled { background-color: #222; color: #777; }
        QPushButton#DangerButton { background-color: #dc3545; }
        QPushButton#DangerButton:hover { background-color: #c82333; }
        QComboBox::drop-down { border: none; }
        QPushButton#SuccessButton { background-color: #28a745; }
        QPushButton#SuccessButton:hover { background-color: #218838; }
        QLineEdit, QSpinBox {
            background-color: #2D2D2D;
            color: #FFFFFF;
            border: 1px solid #555555;
            border-radius: 4px;
            padding: 8px;
        }
        QLabel { color: #FFFFFF; }
    """)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())