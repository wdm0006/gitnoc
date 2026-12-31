"""File, repository and committer names come from the analysed repositories.

DataTables and the nvd3 tooltip both insert strings as HTML, so the scripts that
feed them have to escape.  These tests run the shipped scripts under node with
the libraries stubbed.
"""
import json
import os
import shutil
import subprocess

import pytest

STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'gitnoc', 'static')
PAYLOAD = '<img src=x onerror="alert(1)">'

pytestmark = pytest.mark.skipif(shutil.which('node') is None, reason='needs node')


def _run(source):
    result = subprocess.run(['node', '-e', source], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def _script(name):
    with open(os.path.join(STATIC, 'js', name)) as f:
        return f.read()


def test_file_change_rates_table_renders_every_column_as_text():
    stub = """
    var options;
    var document = {};
    function $(target) {
      return {ready: function (fn) { fn(); }, DataTable: function (o) { options = o; }};
    }
    $.fn = {dataTable: {render: {text: function () { return 'text'; }}}};
    """
    options = _run(stub + _script('file_change_rates.js') + ';console.log(JSON.stringify(options));')
    assert {'targets': '_all', 'render': 'text'} in options['columnDefs']


@pytest.mark.parametrize('chart', ['cumulative_author_blame', 'cumulative_project_blame'])
def test_blame_tooltip_escapes_series_names(chart):
    stub = """
    var shown;
    function chainable(extra) {
      var proxy = new Proxy(function () {}, {
        get: function (t, k) { return k in extra ? extra[k] : proxy; },
        apply: function () { return proxy; }
      });
      return proxy;
    }
    var tooltip = {data: function (d) { shown = d; return tooltip; }};
    var chart = chainable({interactiveLayer: {tooltip: tooltip}});
    var document = {getElementById: function () { return {style: {}}; }};
    var d3 = chainable({json: function () {}});
    var nv = {
      addGraph: function (fn) { fn(); },
      models: {stackedAreaChart: function () { return chart; }},
      utils: {windowResize: function () {}}
    };
    """
    drive = ';%s([{key: "a", values: []}]);tooltip.data({series: [{key: %s}]});console.log(JSON.stringify(shown));' % (
        chart, json.dumps(PAYLOAD))
    shown = _run(stub + _script('cumulative_blame.js') + drive)
    assert shown['series'][0]['key'] == '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;'
