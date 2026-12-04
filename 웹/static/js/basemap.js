/* 웹앱과 지역 통계가 함께 쓰는 OpenFreeMap 배경 지도. */
'use strict';

const FREE_MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron';
const FREE_MAP_DARK_STYLE = 'https://tiles.openfreemap.org/styles/fiord';

function localMapStyle(style, dark) {
  const colors = dark ? { water: '#303e59', park: '#3f6153' } : { water: '#c1dce6', park: '#dce9d9' };
  return {
    ...style,
    layers: style.layers.map(layer => {
      const field = layer.layout?.['text-field'];
      if (Array.isArray(field) && field[0] === 'case' && field[1]?.[1] === 'name:nonlatin') {
        return { ...layer, layout: { ...layer.layout, 'text-field': [
          'coalesce', ['get', 'name:ko'], ['get', 'name:nonlatin'], ['get', 'name'], ['get', 'name:latin'],
        ] } };
      }
      // 도로와 건물은 차분하게 두고 물과 공원은 서로 구별되게 표시한다.
      const color = colors[layer.id];
      return color ? { ...layer, paint: { ...layer.paint, 'fill-color': color } } : layer;
    }),
  };
}

function mountBasemap(box, options, onFail) {
  const api = window.maplibregl;
  const map = new api.Map({
    container: box,
    attributionControl: { compact: false },
    scrollZoom: false,
    cooperativeGestures: true,
    dragRotate: false,
    maxPitch: 0,
    localIdeographFontFamily: 'system-ui, sans-serif',
    transformRequest: url => ({ url, referrerPolicy: 'strict-origin' }),
    locale: {
      'NavigationControl.ZoomIn': '확대',
      'NavigationControl.ZoomOut': '축소',
      'CooperativeGesturesHandler.MobileHelpText': '손가락 두 개로 지도를 움직이세요',
    },
    ...options,
  });
  let closed = false;
  let loaded = false;
  const timer = setTimeout(fail, 10000);
  box.setAttribute('aria-busy', 'true');

  function destroy() {
    if (closed) return;
    closed = true;
    clearTimeout(timer);
    box.setAttribute('aria-busy', 'false');
    map.remove();
  }

  function fail() {
    // 지도 이벤트 처리가 끝난 뒤 목록으로 전환한다.
    Promise.resolve().then(() => {
      if (closed) return;
      destroy();
      onFail();
    });
  }

  try {
    const dark = window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
    map.touchZoomRotate.disableRotation();
    map.addControl(new api.NavigationControl({ showCompass: false }), 'top-left');
    map.once('load', () => {
      if (closed) return;
      loaded = true;
      clearTimeout(timer);
      box.setAttribute('aria-busy', 'false');
    });
    map.on('error', () => { if (!loaded) fail(); });
    map.on('webglcontextlost', fail);
    map.setStyle(dark ? FREE_MAP_DARK_STYLE : FREE_MAP_STYLE,
      { transformStyle: (_previous, style) => localMapStyle(style, dark) });
  } catch (error) {
    destroy();
    throw error;
  }
  return { map, destroy };
}
