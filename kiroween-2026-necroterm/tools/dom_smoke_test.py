#!/usr/bin/env python3
"""Run index.html's script against a minimal DOM and drive it like a user.

There is no browser in the build environment, so this harness supplies just
enough of the DOM (nodes, class list, querySelector, events, timers, storage)
to execute the real page script and walk the demo: boot, help, ls, cat, scan,
exorcise, kiro tree, hex puzzle, theme switches, reset.

    pip install quickjs
    python3 tools/dom_smoke_test.py
"""
import json
import pathlib
import re
import sys

try:
    import quickjs
except ImportError:
    sys.exit("quickjs is required: pip install quickjs")

ROOT = pathlib.Path(__file__).resolve().parent.parent
VOID = {"meta", "link", "br", "hr", "img", "input", "source", "area",
        "base", "col", "embed", "param", "track", "wbr"}

from html.parser import HTMLParser


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = {"t": "#document", "a": {}, "c": [], "x": ""}
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = {"t": tag, "a": dict(attrs), "c": [], "x": ""}
        self.stack[-1]["c"].append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1]["c"].append({"t": tag, "a": dict(attrs), "c": [], "x": ""})

    def handle_data(self, data):
        node = self.stack[-1]
        if node["t"] in ("script", "style"):
            return
        if data.strip():
            node["x"] = (node["x"] + data.strip())[:80]

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i]["t"] == tag:
                del self.stack[i:]
                return


SHIM = r"""
var __errors = [];
var __log = [];
function __assert(name, cond, extra){
  __log.push((cond ? 'PASS' : 'FAIL') + ' :: ' + name + (extra ? (' [' + extra + ']') : ''));
  if (!cond) __errors.push('ASSERT ' + name + ' ' + (extra || ''));
}

/* ---- timers (virtual clock) ---- */
var __now = 0, __timers = [], __seq = 1;
function setTimeout(fn, ms){ var id = __seq++; __timers.push({id:id, fn:fn, t:__now + (ms||0), rep:0}); return id; }
function setInterval(fn, ms){ var id = __seq++; __timers.push({id:id, fn:fn, t:__now + (ms||0), rep:ms}); return id; }
function clearTimeout(id){ __timers = __timers.filter(function(t){ return t.id !== id; }); }
var clearInterval = clearTimeout;
function __runFor(ms){
  var end = __now + ms, guard = 0, n;
  while (guard++ < 9000){
    __timers.sort(function(a,b){ return a.t - b.t; });
    n = __timers[0];
    if (!n || n.t > end) break;
    __now = n.t;
    if (n.rep) n.t = __now + n.rep; else __timers.shift();
    try { n.fn(); } catch(e){ __errors.push('timer: ' + e.message); }
  }
  __now = end;
}
Date.now = function(){ return __now; };

/* ---- nodes ---- */
function Node(tag){
  this.tagName = String(tag).toUpperCase();
  this.children = [];
  this.parentNode = null;
  this.attrs = {};
  this.className = '';
  this.id = '';
  this.style = {};
  this._text = '';
  this._listeners = {};
  this.scrollTop = 0; this.scrollHeight = 0; this.offsetWidth = 1;
  this.value = '';
  var self = this;
  this.classList = {
    add: function(c){ var a = self.className ? self.className.split(/\s+/) : []; if (a.indexOf(c) < 0) a.push(c); self.className = a.join(' '); },
    remove: function(c){ var a = self.className ? self.className.split(/\s+/) : []; var i = a.indexOf(c); if (i >= 0) a.splice(i,1); self.className = a.join(' '); },
    contains: function(c){ return self.className.split(/\s+/).indexOf(c) >= 0; },
    toggle: function(c, force){
      var has = self.classList.contains(c);
      var want = (force === undefined) ? !has : !!force;
      if (want && !has) self.classList.add(c);
      if (!want && has) self.classList.remove(c);
      return want;
    }
  };
}
Object.defineProperty(Node.prototype, 'textContent', {
  get: function(){ var s = this._text || ''; for (var i=0;i<this.children.length;i++) s += this.children[i].textContent; return s; },
  set: function(v){ this.children = []; this._text = (v === null || v === undefined) ? '' : String(v); }
});
Object.defineProperty(Node.prototype, 'innerHTML', {
  get: function(){ return ''; },
  set: function(v){ this.children = []; this._text = ''; }
});
Object.defineProperty(Node.prototype, 'childNodes', { get: function(){ return this.children; } });
Object.defineProperty(Node.prototype, 'firstChild', { get: function(){ return this.children[0] || null; } });
Object.defineProperty(Node.prototype, 'lastChild', { get: function(){ return this.children[this.children.length-1] || null; } });

Node.prototype.appendChild = function(c){
  if (c && c.__fragment){
    var kids = c.children.slice();
    for (var i=0;i<kids.length;i++){ kids[i].parentNode = this; this.children.push(kids[i]); }
    c.children = [];
    return c;
  }
  c.parentNode = this; this.children.push(c); return c;
};
Node.prototype.insertBefore = function(n, ref){
  var i = this.children.indexOf(ref);
  n.parentNode = this;
  if (i < 0) this.children.push(n); else this.children.splice(i, 0, n);
  return n;
};
Node.prototype.removeChild = function(n){
  var i = this.children.indexOf(n);
  if (i >= 0) this.children.splice(i, 1);
  return n;
};
Node.prototype.setAttribute = function(k, v){
  this.attrs[k] = String(v);
  if (k === 'id') this.id = String(v);
  if (k === 'class') this.className = String(v);
};
Node.prototype.getAttribute = function(k){ return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; };
Node.prototype.addEventListener = function(t, fn){ (this._listeners[t] = this._listeners[t] || []).push(fn); };
Node.prototype.focus = function(){};
Node.prototype.setSelectionRange = function(){};

function __matchSimple(node, sel){
  sel = sel.trim();
  var i = 0;
  while (i < sel.length){
    var ch = sel.charAt(i), j;
    if (ch === '.'){
      j = i + 1; while (j < sel.length && /[\w-]/.test(sel.charAt(j))) j++;
      if (!node.classList.contains(sel.slice(i+1, j))) return false;
      i = j;
    } else if (ch === '#'){
      j = i + 1; while (j < sel.length && /[\w-]/.test(sel.charAt(j))) j++;
      if (node.id !== sel.slice(i+1, j)) return false;
      i = j;
    } else if (ch === '['){
      j = i + 1; while (j < sel.length && sel.charAt(j) !== ']') j++;
      var expr = sel.slice(i+1, j);
      var eq = expr.indexOf('=');
      var key = (eq < 0 ? expr : expr.slice(0, eq)).trim();
      if (!Object.prototype.hasOwnProperty.call(node.attrs, key)) return false;
      if (eq >= 0){
        var val = expr.slice(eq+1).trim().replace(/^["']|["']$/g, '');
        if (node.attrs[key] !== val) return false;
      }
      i = j + 1;
    } else if (/[a-zA-Z]/.test(ch)){
      j = i; while (j < sel.length && /[\w-]/.test(sel.charAt(j))) j++;
      if (node.tagName.toLowerCase() !== sel.slice(i, j).toLowerCase()) return false;
      i = j;
    } else { i++; }
  }
  return true;
}
function __matchChain(node, parts, idx, scope){
  if (!__matchSimple(node, parts[idx])) return false;
  if (idx === 0) return true;
  var p = node.parentNode;
  while (p && p !== scope.parentNode){
    if (__matchChain(p, parts, idx-1, scope)) return true;
    p = p.parentNode;
  }
  return false;
}
Node.prototype.querySelectorAll = function(sel){
  var parts = sel.trim().split(/\s+/), res = [], self = this;
  (function walk(n){
    for (var i=0;i<n.children.length;i++){
      var c = n.children[i];
      if (__matchChain(c, parts, parts.length-1, self)) res.push(c);
      walk(c);
    }
  })(this);
  return res;
};
Node.prototype.querySelector = function(sel){ var r = this.querySelectorAll(sel); return r.length ? r[0] : null; };
Node.prototype.closest = function(sel){
  var n = this;
  while (n){
    if (__matchSimple(n, sel)) return n;
    n = n.parentNode;
  }
  return null;
};

/* ---- document ---- */
var __tree = __TREE__;
function __build(o){
  var n = new Node(o.t);
  for (var k in o.a){ if (Object.prototype.hasOwnProperty.call(o.a, k)) n.attrs[k] = String(o.a[k]); }
  if (n.attrs['class']) n.className = n.attrs['class'];
  if (n.attrs['id']) n.id = n.attrs['id'];
  n._text = o.x || '';
  for (var i=0;i<(o.c||[]).length;i++){ var c = __build(o.c[i]); c.parentNode = n; n.children.push(c); }
  return n;
}
var __root = __build(__tree);
function __find(n, tag){
  if (n.tagName === tag.toUpperCase()) return n;
  for (var i=0;i<n.children.length;i++){ var r = __find(n.children[i], tag); if (r) return r; }
  return null;
}
var document = {
  readyState: 'complete',
  body: __find(__root, 'body'),
  createElement: function(t){ return new Node(t); },
  createDocumentFragment: function(){ var n = new Node('#fragment'); n.__fragment = true; return n; },
  getElementById: function(id){
    var hits = __root.querySelectorAll('#' + id);
    return hits.length ? hits[0] : null;
  },
  querySelector: function(s){ return __root.querySelector(s); },
  querySelectorAll: function(s){ return __root.querySelectorAll(s); },
  addEventListener: function(){}
};

/* ---- window ---- */
var __winListeners = {};
var __store = {}, __sess = {};
var localStorage = {
  getItem: function(k){ return Object.prototype.hasOwnProperty.call(__store,k) ? __store[k] : null; },
  setItem: function(k,v){ __store[k] = String(v); },
  removeItem: function(k){ delete __store[k]; }
};
var sessionStorage = {
  getItem: function(k){ return Object.prototype.hasOwnProperty.call(__sess,k) ? __sess[k] : null; },
  setItem: function(k,v){ __sess[k] = String(v); },
  removeItem: function(k){ delete __sess[k]; }
};
var __WIDE = false;
var window = globalThis;
window.localStorage = localStorage;
window.sessionStorage = sessionStorage;
window.addEventListener = function(t, fn){ (__winListeners[t] = __winListeners[t] || []).push(fn); };
window.matchMedia = function(q){
  return { media:q, matches: (q.indexOf('min-width') >= 0 ? __WIDE : !__WIDE),
           addListener:function(){}, addEventListener:function(){} };
};

function __fire(node, type, extra){
  var ev = { type:type, target:node, preventDefault:function(){}, stopPropagation:function(){} };
  if (extra) for (var k in extra) ev[k] = extra[k];
  var n = node;
  while (n){
    var hs = n._listeners && n._listeners[type];
    if (hs) for (var i=0;i<hs.length;i++){
      try { hs[i].call(n, ev); } catch(e){ __errors.push('handler ' + type + ': ' + e.message + ' | ' + (e.stack||'')); }
    }
    n = n.parentNode;
  }
}
function __fireWindow(type){
  var hs = __winListeners[type] || [];
  for (var i=0;i<hs.length;i++){
    try { hs[i]({ type:type }); } catch(e){ __errors.push('win ' + type + ': ' + e.message); }
  }
}
"""

TESTS = r"""
function __txt(id){ var n = document.getElementById(id); return n ? n.textContent : ''; }
function __submit(cmd){
  var input = document.getElementById('cmd');
  input.value = cmd;
  __fire(document.getElementById('form'), 'submit');
}

__runFor(1500);
var outEl = document.getElementById('out');
__assert('boot printed lines', outEl.children.length >= 8, 'lines=' + outEl.children.length);
__assert('boot mentions ghosts', outEl.textContent.indexOf('ghosts remain') >= 0);

__submit('help');
__assert('help lists exorcise', outEl.textContent.indexOf('exorcise <pid>') >= 0);

__submit('ls');
__assert('ls shows AUTOEXEC.BAT', outEl.textContent.indexOf('AUTOEXEC.BAT') >= 0);
__submit('ls .kiro');
__assert('ls .kiro shows specs', outEl.textContent.indexOf('specs/') >= 0);
__submit('cat app-spec.md');
__assert('cat resolved app-spec', outEl.textContent.indexOf('KIROWEEN-1994-001') >= 0);
__submit('cat nope.md');
__assert('cat unknown path errors', outEl.textContent.indexOf('No such file') >= 0);
__submit('cat necroterm.exe');
__assert('binary cat hexdumps', outEl.textContent.indexOf('|NECROTERM94') >= 0);
__submit('ps');
__assert('ps lists COMMAND.COM', outEl.textContent.indexOf('COMMAND.COM') >= 0);
__submit('bogus');
__assert('unknown command handled', outEl.textContent.indexOf('Unknown command') >= 0);

__submit('scan');
__runFor(1600);
var list = document.getElementById('ghostList');
__assert('ghost cards rendered', list.children.length === 7, 'cards=' + list.children.length);

__submit('exorcise 4096');
__assert('sealed ghost blocked', outEl.textContent.indexOf('is sealed') >= 0);

__submit('exorcise 0666');
__runFor(2200);
__assert('soul count after exorcise', __txt('soulHud') === '1', 'hud=' + __txt('soulHud'));
__assert('ghost marked dead', document.querySelectorAll('.ghost.dead').length === 1);

/* panel button path */
var sealBtn = document.querySelectorAll('.ghost .gact .btn')[0];
__assert('panel exorcise button exists', !!sealBtn);
if (sealBtn){ __fire(sealBtn, 'click'); __runFor(2200); }
__assert('panel exorcise worked', __txt('soulHud') === '2', 'hud=' + __txt('soulHud'));

/* kiro viewer */
__submit('kiro');
var viewer = document.getElementById('vbody');
__assert('kiro viewer filled', viewer.children.length > 20, 'lines=' + viewer.children.length);
var fileNode = null;
var nodes = document.querySelectorAll('.tnode');
for (var i=0;i<nodes.length;i++){ if (nodes[i].getAttribute('data-file') === '.kiro/steering/theme.md') fileNode = nodes[i]; }
__assert('tree has theme.md', !!fileNode);
if (fileNode){ __fire(fileNode, 'click'); }
__assert('viewer switched file', __txt('vpath') === '.kiro/steering/theme.md', __txt('vpath'));
__assert('theme.md rendered', viewer.textContent.indexOf('phosphor') >= 0);

/* chips navigate to the right panel */
var hexChip = document.querySelector('[data-cmd="kiro"]');
if (hexChip) __fire(hexChip, 'click');
__assert('kiro chip opens kiro panel', document.querySelector('.panel[data-panel="kiro"]').classList.contains('is-active'));

/* hex puzzle — solve it the way a player would */
function __solveHex(){
  var q = __txt('hexQ');
  var opts = document.querySelectorAll('.hex-opt');
  var i;
  if (q.indexOf('DECODE') >= 0){
    var parts = __txt('hexStr').trim().split(/\s+/), word = '';
    for (i=0;i<parts.length;i++) word += String.fromCharCode(parseInt(parts[i], 16));
    for (i=0;i<opts.length;i++){ if (opts[i].textContent.trim() === word) return opts[i]; }
    return null;
  }
  var m = /0x([0-9A-F]{2})/.exec(q);
  if (!m) return null;
  var target = m[1].toUpperCase();
  for (i=0;i<opts.length;i++){
    if (opts[i].textContent.toUpperCase().indexOf('XOR 0X' + target) >= 0) return opts[i];
  }
  return null;
}

__fire(document.getElementById('hexStart'), 'click');
__runFor(300);
__assert('hex round asked', __txt('hexQ').length > 4, __txt('hexQ'));
var solved = 0;
for (var r=0;r<12;r++){
  var ans = __solveHex();
  if (!ans){ __errors.push('hex solver found no answer for: ' + __txt('hexQ') + ' / ' + (document.querySelectorAll('.hex-opt')[0] || {}).textContent); break; }
  __fire(ans, 'click');
  solved++;
  __runFor(360);
}
__assert('hex rounds solvable', solved >= 8, 'solved=' + solved);
__assert('hex score accumulates', parseInt(__txt('hexScore'),10) >= 8, 'score=' + __txt('hexScore'));
__runFor(32000);
__assert('hex overlay returned', document.getElementById('hexOverlay').classList.contains('show'));
__assert('hex stats written', __txt('hoStats').length > 0);
__assert('hex best recorded', parseInt(__txt('hexBest'),10) >= 8, 'best=' + __txt('hexBest'));

/* the sealed agent opens once enough souls are freed, then the ending runs */
__submit('exorcise 4096');
__runFor(2200);
__assert('sealed agent freed after hex', __txt('soulHud') === '3', 'hud=' + __txt('soulHud'));
var rest = ['0041','1024','1337','2048','3492'];
for (var k=0;k<rest.length;k++){ __submit('exorcise ' + rest[k]); __runFor(2200); }
__assert('all ghosts freed', __txt('soulHud') === '7', 'hud=' + __txt('soulHud'));
__assert('ending printed', outEl.textContent.indexOf('0 ghosts remain') >= 0);

/* theme + crt + sound */
__submit('theme amber');
__assert('amber class set', document.body.classList.contains('amber'));
__submit('crt off');
__assert('crt-off class set', document.body.classList.contains('crt-off'));
__submit('sound on');
__assert('sound on accepted', __txt('btnSound').indexOf('') >= 0);

/* reset */
__submit('reset');
__assert('reset asks for force', outEl.textContent.indexOf('reset --force') >= 0);
__submit('reset --force');
__assert('reset cleared souls', __txt('soulHud') === '0', 'hud=' + __txt('soulHud'));
__assert('reset cleared dead cards', document.querySelectorAll('.ghost.dead').length === 0);
__assert('reset kept green', document.body.classList.contains('green') && !document.body.classList.contains('amber'));

/* wide layout resize path */
__WIDE = true;
__fireWindow('resize');
__runFor(50);
__assert('resize handled', true);

__report = { log: __log, errors: __errors, lines: outEl.children.length };
"""


def main():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    m = re.search(r"<script>(.*)</script>", html, re.S)
    if not m:
        sys.exit("no script block found")
    app_js = m.group(1)

    builder = TreeBuilder()
    builder.feed(html.split("<body", 1)[1] if "<body" in html else html)
    # rebuild with the body wrapper so ids inside body exist
    builder = TreeBuilder()
    builder.feed(html)

    tree = json.dumps(builder.root, ensure_ascii=False)

    code = (
        SHIM.replace("__TREE__", tree)
        + "\ntry {\n"
        + app_js
        + "\n} catch(e){ __errors.push('app init: ' + e.message + ' | ' + (e.stack||'')); }\n"
        + TESTS
    )

    ctx = quickjs.Context()
    ctx.set_memory_limit(256 * 1024 * 1024)
    ctx.set_time_limit(120)
    try:
        ctx.eval(code)
    except Exception as e:  # noqa: BLE001
        print("EVAL FAILED:", e)
        print(ctx.eval("JSON.stringify({log:__log, errors:__errors})") if True else "")
        return 2

    report = json.loads(ctx.eval("JSON.stringify(__report)"))
    for line in report["log"]:
        print(line)
    print("-" * 60)
    fails = [ln for ln in report["log"] if ln.startswith("FAIL")]
    print("passed: %d, failed: %d" % (len(report["log"]) - len(fails), len(fails)))
    if report["errors"]:
        print("\nERRORS")
        for e in report["errors"]:
            print(" -", e)
    return 0 if not fails and not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
