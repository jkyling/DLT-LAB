"""
DLT-LAB V5.2

Recommendation Validator

职责:

1. 推荐结果合法性验证
2. 大乐透号码规则验证
3. 推荐列表验证
4. 排序验证
5. RecommendationEngine接口兼容


Version:
    1.0.0
"""

from __future__ import annotations

from typing import (
    Any,
    Dict,
    List,
)


class RecommendationValidationError(
    Exception
):
    pass



class RecommendationValidator:
    """
    推荐结果验证器
    """

    VERSION = "1.0.0"


    SUPPORTED_MODE = {

        "single",

        "dantuo",

        "dan",

        "tuo",

    }


    FRONT_MIN = 1
    FRONT_MAX = 35

    BACK_MIN = 1
    BACK_MAX = 12



    def __init__(self):

        self.last_result = None



    # ==================================================
    # 主验证入口
    # ==================================================

    def validate(
        self,
        recommendation,
        raise_error=False,
    ):

        errors = []

        warnings = []


        if not isinstance(
            recommendation,
            dict,
        ):

            errors.append(
                "推荐结果必须是dict"
            )

            return self._finish(
                errors,
                warnings,
                raise_error,
            )


        request = (
            recommendation.get(
                "request",
                {}
            )
        )


        mode = request.get(
            "mode"
        )


        if mode is None:

            mode = "single"



        if mode not in self.SUPPORTED_MODE:

            errors.append(
                f"不支持的推荐模式: {mode}"
            )



        recommendations = (
            recommendation.get(
                "recommendations"
            )
        )


        if recommendations is None:

            # 兼容单票

            if (
                "front"
                in recommendation
                and
                "back"
                in recommendation
            ):

                recommendations = [
                    recommendation
                ]

            else:

                errors.append(
                    "缺少recommendations"
                )



        if recommendations is not None:

            if not isinstance(
                recommendations,
                list,
            ):

                errors.append(
                    "recommendations必须是list"
                )

            else:

                for index,item in enumerate(
                    recommendations
                ):

                    item_errors = (
                        self.validate_ticket(
                            item
                        )
                    )


                    for e in item_errors:

                        errors.append(
                            f"第{index+1}注:{e}"
                        )



        return self._finish(
            errors,
            warnings,
            raise_error,
        )


    # ==========================================================
    # 验证结果封装
    # ==========================================================

    def _finish(
        self,
        errors,
        warnings,
        raise_error=True,
    ):
        """
        统一验证结果。

        """

        valid = (
            len(errors) == 0
        )

        result = {

            "valid":
                valid,

            "errors":
                list(errors),

            "warnings":
                list(warnings),

            "error_count":
                len(errors),

            "warning_count":
                len(warnings),

            "version":
                self.VERSION,

        }


        if (
            not valid
            and
            raise_error
        ):

            raise RecommendationValidationError(
                "推荐结果验证失败:\n"
                +
                "\n".join(errors)
            )


        return result



    # ==========================================================
    # 批量验证
    # ==========================================================

    def validate_batch(
        self,
        tickets,
        raise_error=False,
    ):
        """
        批量验证彩票。


        返回:

        [
            result,
            result,
        ]

        """

        if not isinstance(
            tickets,
            list,
        ):

            raise TypeError(
                "tickets必须是list"
            )


        results = []


        for ticket in tickets:

            results.append(

                self.validate(
                ticket,
                raise_error=raise_error,
                )
            )


        return results



    # ==========================================================
    # 推荐列表验证
    # ==========================================================

    def validate_recommendations(
    self,
    recommendations,
    raise_error=False,
):
     """
    验证推荐列表。

    """

     return self.validate_batch(
        recommendations,
        raise_error=raise_error,
    )


    # ==========================================================
    # 排序
    # ==========================================================

    def sort(
        self,
        recommendations,
        reverse=True,
    ):
        """
        按 final_score 排序。
        """

        if not isinstance(
            recommendations,
            list,
        ):

            return []


        return sorted(
            recommendations,
            key=lambda x:
                x.get(
                    "final_score",
                    0
                ),
            reverse=reverse,
        )



    # ==========================================================
    # 信息
    # ==========================================================

    def info(self):

        return {

            "version":
                self.VERSION,

            "name":
                "RecommendationValidator",

            "supported_mode":
                list(
                    self.SUPPORTED_MODE
                ),

        }


    # ==================================================
    # 单票号码验证
    # ==================================================

    def validate_ticket(
        self,
        ticket,
    ):

        errors=[]


        if not isinstance(
            ticket,
            dict,
        ):

            return [
                "票据必须是dict"
            ]



        front = ticket.get(
            "front",
            []
        )

        back = ticket.get(
            "back",
            []
        )


        if len(front)!=5:

            errors.append(
                "前区必须5个号码"
            )


        if len(back)!=2:

            errors.append(
                "后区必须2个号码"
            )


        if len(front)==5:


            if len(set(front))!=5:

                errors.append(
                    "前区存在重复号码"
                )


            for n in front:

                if not (
                    self.FRONT_MIN
                    <= n
                    <= self.FRONT_MAX
                ):

                    errors.append(
                        f"前区号码非法:{n}"
                    )



        if len(back)==2:


            if len(set(back))!=2:

                errors.append(
                    "后区存在重复号码"
                )


            for n in back:

                if not (
                    self.BACK_MIN
                    <= n
                    <= self.BACK_MAX
                ):

                    errors.append(
                        f"后区号码非法:{n}"
                    )



        return errors
    # ==========================================================
    # 批量验证
    # ==========================================================

    def validate_batch(
        self,
        tickets,
        raise_error=False,
    ):
        """
        批量验证推荐票。

        输入:

        [
          {
            "front":[1,2,3,4,5],
            "back":[1,2]
           },
           ...
        ]

        返回:

        [
           {
            "valid":True,
            ...
           },
          ...
        ]

        """

        if not isinstance(
            tickets,
             list,
    ):
            raise TypeError(
            "tickets必须是list"
        )


        results = []


        for ticket in tickets:

            result = self.validate(
                ticket,
                raise_error=raise_error,
            )

            results.append(
                result
        )


        return results

    # ==========================================================
    # 推荐列表验证
    # ==========================================================

    def validate_recommendations(
        self,
        recommendations,
        raise_error=False,
    ):
        """
        验证推荐号码列表。

        支持:

        [
            {
                front:[1,2,3,4,5],
                back:[1,2]
            }
        ]

        """

        return self.validate_batch(
            recommendations,
            raise_error=raise_error,
        )



    # ==========================================================
    # 排序
    # ==========================================================

    def sort(
        self,
        data,
        reverse=True,
    ):
        """
        根据final_score排序。

        Parameters
        ----------

        data:
            推荐列表


        reverse:
            True 高分优先

        """


        if not isinstance(
            data,
            list,
        ):

            return []


        return sorted(
            data,
            key=lambda x:
                x.get(
                    "final_score",
                    0,
                )
                if isinstance(
                    x,
                    dict,
                )
                else 0,

            reverse=reverse,
        )



    # ==========================================================
    # 信息
    # ==========================================================

    def info(
        self,
    ):
        """
        Validator状态信息。
        """


        return {

            "version":
                self.VERSION,


            "name":
                "RecommendationValidator",


            "supported_modes":
                [
                    "single",
                    "dantuo",
                    "append",
                ],


            "status":
                "ready",
        }