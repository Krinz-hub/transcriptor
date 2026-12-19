if (/^#(up|sample|p)_/.test(location.hash)) location.replace('/studio' + location.hash)
const fan = document.querySelector('.fan')
const toggle = document.querySelector('#pause')
function paused(state) {
  fan.classList.toggle('paused', state)
  toggle.setAttribute('aria-label', state ? 'Play animation' : 'Pause animation')
  toggle.textContent = state ? '▶' : 'Ⅱ'
}
paused(matchMedia('(prefers-reduced-motion: reduce)').matches)
toggle.onclick = () => paused(!fan.classList.contains('paused'))
let playing
document.querySelectorAll('[data-sound]').forEach((button) => {
  button.onclick = () => {
    playing?.pause()
    playing = new Audio('/sfx/files/' + button.dataset.sound + '.wav')
    playing.volume = 0.22
    playing.play()
    const text = button.previousElementSibling
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
      text.animate(
        [
          { transform: 'translateY(7px) scale(.9)', opacity: 0.5 },
          { transform: 'scale(1.06)', offset: 0.6 },
          { transform: 'none' },
        ],
        { duration: 380 },
      )
  }
})
