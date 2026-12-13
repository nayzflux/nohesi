import { existsSync } from 'node:fs'
import { writeFile } from 'node:fs/promises'
import { relative } from 'node:path'

// Drop a previous run in .tests/before to enable the comparison slider.
export async function gallery(output, reviewed, count) {
  const baseline = process.env.MAP_BASELINE || '.tests/before'
  const before = relative(output, baseline).replaceAll('\\', '/')
  const cards = reviewed.map(name => {
    const available = before && existsSync(baseline + '/' + name + '.png')
    const reference = available ? '<img class="before" src="' + before + '/' + name + '.png" alt="Avant">' : ''
    return '<figure><figcaption>' + name.replaceAll('-', ' ') + '</figcaption><div>' +
      '<img src="' + name + '.png" alt="Après">' + reference + '</div></figure>'
  })
  const html = `<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<title>Rhône Rush · Revue de la carte</title>
<style>
  body { margin: 0 auto; max-width: 1150px; background: #10161c; color: #eef4ed; font: 16px system-ui; }
  header { position: sticky; top: 0; z-index: 1; background: #10161cf5; padding: 18px; }
  label { display: flex; align-items: center; gap: 20px; }
  input { flex: 1; accent-color: #d3ff39; }
  figure { margin: 0 18px 30px; }
  figcaption { margin: 8px 0; text-transform: capitalize; }
  div { position: relative; }
  img { display: block; width: 100%; }
  .before { position: absolute; inset: 0; clip-path: inset(0 var(--cut, 50%) 0 0); }
</style>
<header>
  <strong>Rhône Rush · ${reviewed.length} vues · ${count} ancrages vérifiés</strong>
  <label>Avant <input type="range" min="0" max="100" value="50"> Après</label>
</header>
${cards.join('\n')}
<script>
  const slider = document.querySelector('input')
  slider.oninput = () => document.body.style.setProperty('--cut', slider.value + '%')
  if (!document.querySelector('.before')) slider.parentElement.remove()
</script>
</html>`
  await writeFile(output + '/index.html', html)
}
