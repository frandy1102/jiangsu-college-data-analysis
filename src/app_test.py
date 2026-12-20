"""离线执行 Streamlit 页面，检查四个标签及城市筛选。"""
from pathlib import Path
from streamlit.testing.v1 import AppTest
import json
here = Path(__file__).resolve().parent
app = AppTest.from_file(str(here / "app.py"),default_timeout=90).run()
assert not app.exception, app.exception
tabs = [i.label for i in app.tabs]
assert len(tabs)==4 and not app.error
app.multiselect(key="cities").select("南京").run()
assert not app.exception and not app.error
values = [x.value for x in app.metric]
print(tabs,values)
assert any("1273" == str(x).replace(",","") for x in values)
(here.parent / "reports/tests/app_test.json").write_text(json.dumps(dict(tabs=tabs,city="南京",metrics=values,passed=True),ensure_ascii=False,indent=2),encoding="utf-8")
