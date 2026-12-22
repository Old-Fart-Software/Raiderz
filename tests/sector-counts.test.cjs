// Run the actual inline game script; stub browser I/O, not combat or counters.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test, beforeEach} = require('node:test');

const labels = [];
const drawing = new Proxy({
  fillText: (text, x, y) => labels.push([String(text), x, y]),
  createImageData: (w, h) => ({data: new Uint8ClampedArray(w * h * 4)}),
  createRadialGradient: () => ({addColorStop() {}}),
  createLinearGradient: () => ({addColorStop() {}}),
  measureText: text => ({width: String(text).length * 10}),
}, {get: (object, key) => key in object ? object[key] : () => {}});
const canvas = () => ({style: {}, getContext: () => drawing, addEventListener() {},
  getBoundingClientRect: () => ({left: 0, top: 0, width: 1600, height: 900}), focus() {}});
const context = vm.createContext({
  document: {getElementById: canvas, createElement: canvas},
  innerWidth: 1600, innerHeight: 900, devicePixelRatio: 1,
  navigator: {getGamepads: () => []}, performance: {now: () => 1000},
  addEventListener() {}, requestAnimationFrame() {}, setTimeout() {}, clearTimeout() {},
  speechSynthesis: {cancel() {}, speak() {}, getVoices: () => []}, console,
  Image: class {constructor() {this.complete = false; this.naturalWidth = 0;}},
});
context.window = context;
const html = fs.readFileSync(path.join(__dirname, '..', 'Raiderz.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInContext(script, context, {filename: 'Raiderz.html'});
const run = code => vm.runInContext(code, context);
const value = code => JSON.parse(JSON.stringify(run(code)));
run(`
function counterFixture() {
  FL=Array.from({length:8},()=>Array(8).fill(null)); FL[0][0]=[0,1,2]; FL[7][7]=[0];
  SB=Array.from({length:8},()=>Array(8).fill(false)); SB[1][1]=true;
  OF=[{x:-2,y:0,s:[1]}]; ps=[0,0]; st='play'; paused=false; mode='keyboard';
  th=0; energy=100; fuel=100; dmg=0; score=0; cool=0; wpN=0; mvN=0; BASE=null;
  EN=[]; LS=[]; EM=[]; PT=[]; tgt=null; mdown=false; msgT=0; sbT=0; rsh=0;
  dmgAl=false; fuelAl=false; flash=0; shake=0;
  for(const k in KD) delete KD[k];
  Object.assign(cam,{p:[0,0,0],r:[1,0,0],u:[0,1,0],f:[0,0,1]});
  spawn(FL[0][0]);
  EN.forEach((e,i)=>{e.p=[[0,0,200],[2000,0,2000],[-2000,0,2000]][i];e.hp=1;e.cd=99});
}
function counterShoot(shots=1) {
  const p=EN[0].p;
  for(let i=0;i<shots;i++) LS.push({p:sub(p,[0,0,100]),v:[0,0,4000],l:1});
  update(.05);
}
function counterWarp(x,y) {mx=1206+x*46+22;my=40+y*46+22;panelClick();}
`);
beforeEach(() => run('counterFixture()'));

function checkCount(count) {
  assert.equal(run('(FL[0][0]||[]).length'), count);
  assert.equal(run('EN.length'), count);
  assert.equal(run('FL.flat().filter(Boolean).reduce((n,f)=>n+f.length,0)+OF.reduce((n,f)=>n+f.s.length,0)'), count + 2);
  labels.length = 0;
  run('panel()');
  const sector = labels.filter(([,x,y]) => x === 1228 && y === 68);
  assert.deepEqual(sector, count ? [[String(count),1228,68]] : []);
  assert.ok(labels.some(([text,x,y]) => text === 'ENEMIES  '+(count+1)+'+' && x === 1574 && y === 750));
}
function warp(x, y) {
  run(`counterWarp(${x},${y})`);
  assert.equal(run('st'), 'warp');
  run('update(8)');
  assert.deepEqual(value('ps'), [x,y]);
}

test('ships require the requested number of successful laser hits', () => {
  // base hits are Hawk 2, Raider 1, Striker 3, times 1 at skill 1 rising evenly to times 6 at skill 10, rounded
  for(const [skill,kind,hits] of [[1,1,1],[1,0,2],[1,2,3],[4,1,3],[4,0,5],[4,2,8],[10,1,6],[10,0,12],[10,2,18]]) {
    run(`counterFixture();skill=${skill};EN=[];FL[0][0]=[${kind}];spawn(FL[0][0]);EN[0].p=[0,0,200];EN[0].cd=99`);
    assert.equal(run('EN[0].hp'), hits);
    for(let hit=1;hit<=hits;hit++) {
      run('counterShoot()');
      if(hit<hits) {
        checkCount(1);
        assert.equal(run('EN[0].hp'), hits-hit);
        assert.equal(run('score'), 0);
      } else {
        checkCount(0);
        assert.equal(run(`score`), run(`TY[${kind}].pts`)+250);
      }
    }
  }
  run('skill=1');
});
test('each kill updates the visible sector and total labels', () => {
  checkCount(3);
  for(const count of [2,1,0]) {run('counterShoot()');checkCount(count);}
  assert.equal(run('FL[0][0]'), null);
  assert.equal(run('score'), 850);
  run('update(.05)');
  assert.equal(run('score'), 850, 'Sector-clear bonus is awarded once');
});
test('the last kill updates the count even when the player dies', () => {
  run('EN=EN.slice(0,1);FL[0][0]=[0];dmg=95;EM=[{p:[0,0,-50],v:[0,0,1000],l:1,dm:10}];counterShoot()');
  assert.equal(run('st'), 'over');
  checkCount(0);
  assert.equal(run('score'), 100, 'Death takes priority over the sector-clear bonus');
});
test('a nonfatal hit keeps the count', () => {
  run('EN[0].hp=2;counterShoot()');
  assert.equal(run('EN[0].hp'), 1);
  assert.equal(run('score'), 0);
  checkCount(3);
});
test('same-frame shots skip ships already destroyed', () => {
  run('EN[1].p=EN[0].p;counterShoot(3)');
  checkCount(1);
  assert.deepEqual(value('FL[0][0]'), [2]);
  assert.equal(run('score'), 300);
});
test('partial kills survive leaving and returning to the sector', () => {
  run('counterShoot()'); checkCount(2);
  warp(1,0); warp(0,0); checkCount(2);
  assert.deepEqual(value('EN.map(e=>e.t)'), [1,2]);
});
test('a cleared sector stays empty after returning', () => {
  run('counterShoot();counterShoot();counterShoot()');
  warp(1,0); warp(0,0);
  assert.equal(run('FL[0][0]'), null);
  assert.deepEqual(value('EN'), []);
  assert.equal(run('score'), 850);
});
