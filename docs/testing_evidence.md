# Testing evidence

Executed: 2026-12-15T07:50:43

Command: `python -m pytest -q`

Exit code: 0

```text
============================= test session starts =============================
platform win32 -- Python 3.12.5, pytest-9.1.1, pluggy-1.6.0
rootdir: D:\Amul Sharma\Sem V\CET3012 - Data Technologies\Activaty2\coffee-haven
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.9.0, Faker-37.12.0, html-4.0.2, metadata-3.1.1, ordering-0.6, rerunfailures-16.7, timeout-2.4.0, xdist-3.8.0, seleniumbase-4.58.3
collected 12 items

tests\test_analytics.py ...                                              [ 25%]
tests\test_cleaning.py ......                                            [ 75%]
tests\test_integration.py ...                                            [100%]

============================= 12 passed in 5.75s ==============================

```

## Streamlit page smoke tests

Command: `streamlit.testing.v1.AppTest` on app.py and each page

Exit code: 0

```text
Executive Overview: exceptions=0, charts=2
1_Sales_Analytics: exceptions=0, charts=5
2_Customer_Loyalty: exceptions=0, charts=4
3_Product_Store_Performance: exceptions=0, charts=2
4_Data_Quality: exceptions=0, charts=0

```
