/* Adsterra loader.
 *
 * One script tag per page. The network exposes three fixed-size zones; we load
 * either the desktop or the mobile leaderboard at the top, plus the 300x250
 * rectangle after the tool/article body. Do not load both leaderboards: a
 * hidden iframe still counts as an impression and looks like invalid traffic.
 *
 * Adsterra expects the global `atOptions` to be set immediately before its
 * external script executes. Because dynamically inserted scripts fetch in
 * parallel, we load the queue one at a time and wait for onload/onerror before
 * setting `atOptions` for the next zone.
 */
(function () {
  'use strict';

  var ZONES = {
    topDesktop: { key: '096c7ca659e768c8311f14ab73e9dd59', width: 728, height: 90 },
    topMobile: { key: '87fdfc3eed630be843d5c9c41660dcb3', width: 320, height: 50 },
    inline: { key: 'a19dfa7cee36b99e95ed36a8deea92ec', width: 300, height: 250 }
  };
  var queue = [];
  var running = false;

  function loadNext() {
    if (running || !queue.length) return;
    running = true;
    mount(queue.shift());
  }

  function finish() {
    running = false;
    loadNext();
  }

  function mount(item) {
    var container = item.container;
    var zone = item.zone;
    if (!container) {
      finish();
      return;
    }

    container.hidden = false;
    container.className += ' has-ad';
    var placeholder = container.querySelector('.ad-placeholder');
    if (placeholder) placeholder.innerHTML = '';

    var options = document.createElement('script');
    options.text = 'atOptions = ' + JSON.stringify({
      key: zone.key,
      format: 'iframe',
      height: zone.height,
      width: zone.width,
      params: {}
    }) + ';';
    container.appendChild(options);

    var script = document.createElement('script');
    script.setAttribute('data-cfasync', 'false');
    script.async = false;
    script.src = 'https://bauval.org/22/' + zone.key;

    var done = false;
    var guard = window.setTimeout(function () { complete(true); }, 8000);
    function complete(ok) {
      if (done) return;
      done = true;
      window.clearTimeout(guard);
      script.onload = null;
      script.onerror = null;
      // A loaded script does not guarantee a creative: localhost, blocked
      // requests and no-fill all leave the slot empty. Hide it in that case
      // instead of leaving a blank band on the page.
      if (!ok || !container.querySelector('iframe')) {
        container.hidden = true;
        container.className = container.className.replace(/\s*has-ad\b/, '');
      }
      finish();
    }

    script.onload = function () {
      window.setTimeout(function () { complete(true); }, 400);
    };
    script.onerror = function () { complete(false); };
    container.appendChild(script);
  }

  function init() {
    var page = document.documentElement.getAttribute('data-page') || '';
    if (page === 'home' || page === 'privacy' || page.indexOf('go-course') === 0) return;

    var top = document.getElementById('adTop');
    if (top) {
      var isDesktop = window.matchMedia
        ? window.matchMedia('(min-width: 900px)').matches
        : window.innerWidth >= 900;
      queue.push({ container: top, zone: isDesktop ? ZONES.topDesktop : ZONES.topMobile });
    }

    var inline = document.getElementById('adInline');
    if (inline) queue.push({ container: inline, zone: ZONES.inline });

    loadNext();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
