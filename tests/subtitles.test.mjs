import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatEditedSrt, parseSrt } from '../subtitles.mjs';
test('reads Vietnamese UTF-8 cues and clips to the source duration',()=>{
  assert.deepEqual(parseSrt('\uFEFF1\r\n00:00:00,250 --> 00:00:02,400\r\nXin chào Việt Nam!\r\n',2),[{start:.25,end:2,text:'Xin chào Việt Nam!'}]);
  assert.throws(()=>parseSrt('1\n00:90:00,000 --> 00:00:01,000\nno',2));
});
test('subtitle export maps cues to the cut and sped up timeline',()=>{
  const p={duration:8,segments:[{start:2,end:4,rate:2},{start:6,end:8,rate:1}],captions:[{start:3,end:7,text:'demo'}]};
  assert.deepEqual(parseSrt(formatEditedSrt(p),3),[{start:.5,end:1,text:'demo'},{start:1,end:2,text:'demo'}]);
});
