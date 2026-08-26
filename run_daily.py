import os
import subprocess
import datetime



# ==========================
# 执行命令
# ==========================

def run_cmd(title,cmd):


    print()

    print("="*60)

    print(title)

    print("="*60)


    result=subprocess.run(
        cmd,
        shell=True
    )


    if result.returncode!=0:

        print(
            "执行失败:",
            cmd
        )

        return False


    print(
        "完成"
    )

    return True



# ==========================
# 主流程
# ==========================

def main():


    print()

    print("="*60)

    print(
        "DLT-LAB 自动运行系统 V1.0"
    )

    print(
        datetime.datetime.now()
    )

    print("="*60)



    steps=[


        (
        "1. 更新大乐透历史数据",
        "python crawler/dlt_crawler.py"
        ),



        (
        "2. 导入数据库",
        "python scripts/import_data.py"
        ),



        (
        "3. 热冷分析",
        "python analysis/hot_cold.py"
        ),



        (
        "4. 遗漏分析",
        "python analysis/omission.py"
        ),



        (
        "5. 模型参数优化",
        "python scripts/model_optimizer.py"
        ),



        (
        "6. 生成V4.0推荐",
        "python analysis/dantuo_model_v4.py"
        ),



        (
        "7. 模型报告",
        "python scripts/model_report.py"
        )


    ]



    success=0



    for title,cmd in steps:


        if run_cmd(
            title,
            cmd
        ):

            success+=1



    print()

    print("="*60)

    print(
        "DLT-LAB运行完成"
    )


    print(
        f"成功:{success}/{len(steps)}"
    )

    print("="*60)



if __name__=="__main__":

    main()