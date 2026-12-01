import os
from dotenv import load_dotenv
from shared.contracts import FocusStatus, PomodoroState

load_dotenv()


def main():
    focus_sec = int(os.getenv("FOCUS_DURATION_SEC", 1500))
    print("=== FocusPi 系統啟動測試 ===")
    print(f"預設專注時間：{focus_sec} 秒")
    print(f"目前狀態：{PomodoroState.IDLE.value}")
    print(f"支援的視覺偵測狀態：{[s.value for s in FocusStatus]}")


if __name__ == "__main__":
    main()