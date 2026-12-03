/* Adsterra loader.
 *
 * One script tag per page. The network exposes three fixed-size zones; we load
 * either the desktop or the mobile leaderboard at the top, plus the 300x250
 * rectangle after the tool/article body. Do not load both leaderboards: a
 * hidden iframe still counts as an impression and looks like invalid traffic.
 *
 * Adsterra reads the single global `atOptions` at the moment it builds the
 * iframe, so two zones on one page share one mutable slot. Switching
 * `atOptions` while the previous zone's script is still downloading makes that
 * script build a creative with the *next* zone's size - this is how a 300x250
 * rectangle ended up in the header slot on a 2150px-wide viewport. Two rules
 * keep us safe:
 *
 *   1. Never hand the slot to the next zone until the current script has
 *      fired load/error. bauval.org is slow from some regions (>20s here), so
 *      the old 12s cap expired mid-download.
 *   2. Validate every iframe against the zone that owns the container and drop
 *      the ones that do not match, including late arrivals after handover.
 */
(function () {
  'use strict';

  var ZONES = {
    topDesktop: { key: '096c7ca659e768c8311f14ab73e9dd59', width: 728, height: 90 },
    topMobile: { key: '87fdfc3eed630be843d5c9c41660dcb3', width: 320, height: 50 },
    inline: { key: 'a19dfa7cee36b99e95ed36a8deea92ec', width: 300, height: 250 }
  };

  // Hard ceiling only for a stalled request; the normal handover waits for
  // load/error, however long that takes.
  var SCRIPT_TIMEOUT = 45000;
  // After the script is in memory, give the creative a moment to be injected.
  var IFRAME_GRACE = 1500;
  var SIZE_TOLERANCE = 8;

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

  function show(container) {
    container.hidden = false;
    if (!/\bhas-ad\b/.test(container.className)) container.className += ' has-ad';
  }

  function hide(container) {
    container.hidden = true;
    container.className = container.className.replace(/\s*has-ad\b/, '');
  }

  function sizeOf(iframe) {
    var w = parseInt(iframe.getAttribute('width'), 10);
    var h = parseInt(iframe.getAttribute('height'), 10);
    if (!w || !h) {
      var rect = iframe.getBoundingClientRect();
      w = w || Math.round(rect.width);
      h = h || Math.round(rect.height);
    }
    return { w: w, h: h };
  }

  function matches(iframe, zone) {
    var s = sizeOf(iframe);
    return Math.abs(s.w - zone.width) <= SIZE_TOLERANCE &&
      Math.abs(s.h - zone.height) <= SIZE_TOLERANCE;
  }

  function mount(item) {
    var container = item.container;
    var zone = item.zone;
    if (!container) {
      finish();
      return;
    }

    var placeholder = container.querySelector('.ad-placeholder');
    if (placeholder) placeholder.innerHTML = '';

    // Watch the slot for the whole page life, not just until handover: a zone
    // whose script arrives late can still inject a creative borrowed from the
    // next zone's atOptions.
    if (window.MutationObserver) {
      var observer = new MutationObserver(function () {
        var frames = container.querySelectorAll('iframe');
        for (var i = 0; i < frames.length; i += 1) {
          var frame = frames[i];
          if (matches(frame, zone)) {
            show(container);
          } else {
            if (frame.parentNode) frame.parentNode.removeChild(frame);
            hide(container);
          }
        }
      });
      observer.observe(container, { childList: true, subtree: true });
    }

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

    var settled = false;
    var graceTimer = null;
    var hardStop = null;

    function settle() {
      if (settled) return;
      settled = true;
      window.clearTimeout(graceTimer);
      window.clearTimeout(hardStop);
      // The observer stays attached on purpose: a stalled script that finally
      // runs after handover can still inject the wrong creative into this
      // slot, and that is exactly the case we must keep cleaning up.
      finish();
    }

    // Called once the zone has had its chance: keep a creative that matches,
    // drop one that does not, and collapse the slot when nothing arrived.
    function closeOut() {
      var frame = container.querySelector('iframe');
      if (frame && matches(frame, zone)) {
        show(container);
      } else {
        if (frame && frame.parentNode) frame.parentNode.removeChild(frame);
        hide(container);
      }
      settle();
    }

    script.onload = function () {
      // Script is parsed; the iframe may follow immediately or a beat later.
      graceTimer = window.setTimeout(closeOut, IFRAME_GRACE);
    };
    script.onerror = function () { hide(container); settle(); };

    hardStop = window.setTimeout(closeOut, SCRIPT_TIMEOUT);
    container.appendChild(script);
  }

  // Only the legal page stays ad-free (it uses a separate template, so this is a
  // belt-and-braces guard). Home, tool pages, the blog, the Go course and the
  // evergreen calendar / week / day / year pages all carry ad slots.
  var NO_AD_PAGES = { privacy: 1 };
  var NO_AD_PREFIXES = [];

  function adsAllowed(page) {
    if (NO_AD_PAGES[page]) return false;
    for (var i = 0; i < NO_AD_PREFIXES.length; i += 1) {
      if (page.indexOf(NO_AD_PREFIXES[i]) === 0) return false;
    }
    return true;
  }

  function init() {
    var page = document.documentElement.getAttribute('data-page') || '';
    if (!adsAllowed(page)) return;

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
