import math
import pickle
from pathlib import Path

import streamlit as st
from Orange.data import Domain, Table

# 페이지 설정
st.set_page_config(
    page_title="모의창업 매점 AI 발주 도우미",
    page_icon="🏪",
    layout="centered",
)

MODEL_PATH = Path("school_store_sales_model.pkcls")


@st.cache_resource
def load_model(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def main():
    st.title("🏪 모의창업 매점 AI 발주 도우미")
    st.write(
        "상품 정보와 영업 조건, 오늘의 재고 현황을 입력하면 "
        "내일 예상 판매량과 추가 준비량(발주량)을 계산해 드립니다."
    )

    # 모델 파일 존재 여부 확인
    if not MODEL_PATH.exists():
        st.error(
            f"모델 파일(`{MODEL_PATH}`)을 찾을 수 없습니다. "
            "`app.py`와 같은 폴더에 `school_store_sales_model.pkcls` 파일을 넣어주세요."
        )
        st.stop()

    try:
        model = load_model(MODEL_PATH)
    except Exception as e:
        st.error(f"모델을 불러오는 중 오류가 발생했습니다: {e}")
        st.stop()

    attributes = model.domain.attributes

    with st.form("order_prediction_form"):
        st.subheader("1. 내일 영업 조건 입력")
        st.caption("모델에 저장된 열 이름과 자료형에 맞춰 입력 항목이 자동 구성됩니다.")

        input_values = []
        col1, col2 = st.columns(2)

        for idx, var in enumerate(attributes):
            target_col = col1 if idx % 2 == 0 else col2
            with target_col:
                if var.is_discrete:
                    # 범주형 변수 (예: 상품명, 요일, 학교 행사 여부, 할인 여부 등)
                    val = st.selectbox(
                        label=var.name,
                        options=list(var.values),
                        key=f"attr_{idx}",
                    )
                    input_values.append(val)
                elif var.is_continuous:
                    # 수치형 변수 (예: 판매가격, 이진 숫자형 여부 등)
                    is_price = any(
                        kw in var.name.lower() for kw in ["가격", "price", "단가", "원"]
                    )
                    val = st.number_input(
                        label=var.name,
                        min_value=0.0,
                        value=1000.0 if is_price else 0.0,
                        step=100.0 if is_price else 1.0,
                        format="%.0f" if is_price else "%.2f",
                        key=f"attr_{idx}",
                    )
                    input_values.append(float(val))
                else:
                    val = st.text_input(label=var.name, key=f"attr_{idx}")
                    input_values.append(val)

        st.divider()
        st.subheader("2. 오늘 재고 현황 입력")

        inv_col1, inv_col2 = st.columns(2)
        with inv_col1:
            today_open_stock = st.number_input(
                "오늘 오픈 재고 (개)",
                min_value=0,
                value=20,
                step=1,
            )
        with inv_col2:
            today_sales = st.number_input(
                "오늘 판매량 (개)",
                min_value=0,
                value=15,
                step=1,
            )

        submitted = st.form_submit_button("예측 및 발주량 계산", use_container_width=True)

    if submitted:
        # 오늘 판매량이 오픈 재고보다 큰 경우 안내 표시
        if today_sales > today_open_stock:
            st.warning(
                "⚠️ 오늘 판매량이 오늘 오픈 재고보다 큽니다. "
                "오픈 재고와 판매량 입력값을 다시 확인해 주세요."
            )
            return

        # 남은 재고 계산
        remaining_stock = today_open_stock - today_sales

        # Orange3 모델 입력 테이블 생성 (모델의 Domain 열 이름·자료형 유지)
        try:
            input_domain = Domain(attributes)
            input_table = Table.from_list(input_domain, [input_values])
            raw_prediction = float(model(input_table)[0])
            predicted_sales = max(0.0, raw_prediction)
        except Exception as e:
            st.error(f"예측 중 오류가 발생했습니다: {e}")
            return

        # 추가 준비량 계산: (내일 예상 판매량 - 남은 재고)가 양수면 올림, 아니면 0
        diff = predicted_sales - remaining_stock
        additional_order = math.ceil(diff) if diff > 0 else 0

        st.divider()
        st.subheader("📊 예측 및 발주 결과")

        res_col1, res_col2, res_col3 = st.columns(3)
        res_col1.metric("내일 예상 판매량", f"{predicted_sales:.1f}개")
        res_col2.metric("오늘 남은 재고", f"{remaining_stock}개")
        res_col3.metric("추가 준비량", f"{additional_order}개")

        if additional_order > 0:
            st.info(
                f"내일 예상 판매량({predicted_sales:.1f}개)에 비해 남은 재고({remaining_stock}개)가 "
                f"부족합니다. **{additional_order}개**를 추가로 준비하세요."
            )
        else:
            st.success(
                f"현재 남은 재고({remaining_stock}개)가 내일 예상 판매량({predicted_sales:.1f}개)을 "
                "충분히 감당할 수 있습니다. 추가 준비량은 **0개**입니다."
            )


if __name__ == "__main__":
    main()
