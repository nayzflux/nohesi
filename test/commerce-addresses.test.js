import test from 'node:test'
import assert from 'node:assert/strict'
import { searchAddresses } from '../src/commerce-addresses.js'

test('BAN street entrances resolve accents, street abbreviations, and local coordinates',async()=>{
  const results = await searchAddresses('1 pl Bellecour, Lyon 69002')
  assert.equal(results.length,1)
  assert.deepEqual(results[0],{label:'1 Place Bellecour · Lyon 2e',city:'Lyon 2e',
    street:'Place Bellecour',number:'1',postcode:'69002',x:-212.7,z:-120.5})
  const [office] = await searchAddresses('4 bd Marius Vivier Merle')
  assert.equal(office.postcode,'69003')
  assert.equal(office.street,'Boulevard Marius Vivier-Merle')
})

test('Street numbers and repetitions stay distinct across communes and dates in road names',async()=>{
  const same = await searchAddresses('rue de la République 12')
  assert.ok(same.some(a=>a.postcode==='69002'))
  assert.ok(same.some(a=>a.postcode==='69190'))
  assert.equal((await searchAddresses('12 r de la Republique 69190'))[0].city,'Saint-Fons')
  assert.equal((await searchAddresses('5bis avenue Pasteur Bron'))[0].number,'5 bis')
  assert.equal((await searchAddresses('6 rue du 8 mai 1945'))[0].street,'Rue du 8 Mai 1945')
  assert.equal((await searchAddresses('5 bis avenue',2)).length,2)
  assert.deepEqual(await searchAddresses('Bellecour'),[])
  assert.deepEqual(await searchAddresses('1111 place Bellecour'),[])
  assert.deepEqual(await searchAddresses('69003'),[])
})
