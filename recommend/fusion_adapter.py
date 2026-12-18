"""
DLT-LAB V5.2

Fusion Adapter
==============

ModelFusionEngine 适配层

职责：

Candidate
    ↓
FusionAdapter
    ↓
ModelFusionEngine
    ↓
Final Score


Version:
    1.0.0
"""


from __future__ import annotations


from typing import (
    Any,
    Dict,
    List,
    Optional,
)


class FusionAdapterError(Exception):
    pass



class FusionAdapter:
    """
    ModelFusionEngine Adapter

    对外统一接口：

        fuse()

        fuse_all()

        rank()

        top()

        score_candidate()

        score_candidates()

    """


    VERSION = "1.0.0"



    def __init__(
        self,
        engine,
    ):

        self.engine = engine



    # =========================================================
    # 单个融合
    # =========================================================


    def fuse(
        self,
        candidate: Dict[str, Any],
        context: Optional[Dict[str,Any]]=None,
    ):

        return self.score_candidate(
            candidate,
            context,
        )



    # =========================================================
    # 批量融合
    # =========================================================


    def fuse_all(
        self,
        candidates: List[Dict[str,Any]],
        context=None,
    ):


        return self.score_candidates(
            candidates,
            context,
        )



    # =========================================================
    # 单候选评分
    # =========================================================


    def score_candidate(
        self,
        candidate,
        context=None,
    ):


        if not isinstance(
            candidate,
            dict,
        ):

            raise FusionAdapterError(
                "candidate必须是dict"
            )


        context = (
            context
            if context is not None
            else {}
        )


        # 已有分数直接保留
        if "final_score" in candidate:

            return candidate



        payload = {


            "front":
                candidate.get(
                    "front",
                    []
                ),


            "back":
                candidate.get(
                    "back",
                    []
                ),


            "context":
                context,

        }



        try:

            # 兼容 evaluate

            if hasattr(
                self.engine,
                "evaluate",
            ):

                result = (
                    self.engine.evaluate(
                        payload
                    )
                )


            elif hasattr(
                self.engine,
                "predict",
            ):

                result = (
                    self.engine.predict(
                        payload
                    )
                )


            else:

                result = {}



        except Exception as exc:


            raise FusionAdapterError(
                "ModelFusionEngine评分失败"
            ) from exc



        if result is None:

            result={}



        output = dict(candidate)



        if isinstance(
            result,
            dict,
        ):


            output.update(
                result
            )



        if "final_score" not in output:


            output[
                "final_score"
            ] = 0



        return output



    # =========================================================
    # 批量评分
    # =========================================================


    def score_candidates(
        self,
        candidates,
        context=None,
    ):


        return [

            self.score_candidate(
                item,
                context,
            )

            for item in candidates

        ]



    # =========================================================
    # 排序
    # =========================================================


    def rank(
        self,
        candidates,
    ):


        return sorted(

            candidates,

            key=lambda x:

                x.get(
                    "final_score",
                    0
                ),

            reverse=True,

        )



    # =========================================================
    # TOP
    # =========================================================


    def top(
        self,
        candidates,
        n=10,
    ):


        ranked = self.rank(
            candidates
        )


        return ranked[
            :int(n)
        ]



    # =========================================================
    # 信息
    # =========================================================


    def info(
        self,
    ):


        return {


            "version":
                self.VERSION,


            "name":
                "FusionAdapter",


            "engine":

                type(
                    self.engine
                ).__name__,

        }



# ============================================================
# Smoke Test
# ============================================================


if __name__=="__main__":


    print(
        "FusionAdapter"
    )

    print(
        FusionAdapter.VERSION
    )
    