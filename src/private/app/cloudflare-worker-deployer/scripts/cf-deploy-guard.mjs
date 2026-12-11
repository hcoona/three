export function installDeployGuard(undici, { origin, accountId, worker, limit = 12 }) {
  if (!/^[0-9a-f]{32}$/.test(accountId) || !/^[a-z0-9-]+$/.test(worker) || limit !== 12) {
    throw new Error('Invalid deployment guard');
  }
  const dispatcher = undici.getGlobalDispatcher();
  const target = `/client/v4/accounts/${accountId}/workers/scripts/${worker}`;
  let writes = 0;
  let starts = 0;
  let stopped = false;
  const guarded = new Proxy(dispatcher, {
    get(original, name) {
      if (name === 'dispatch') {
        return (options, handler) => {
          if (stopped) throw new Error('Deployment guard stopped');
          const url = new URL(options.path, String(options.origin));
          const method = String(options.method ?? 'GET').toUpperCase();
          const mutation = method !== 'GET' && method !== 'HEAD';
          const authorizedWrite =
            (method === 'PUT' && url.pathname === target) ||
            (method === 'POST' && url.pathname === `${target}/subdomain`);
          if (
            url.origin !== origin ||
            !url.pathname.startsWith('/client/v4/') ||
            (mutation && (!authorizedWrite || writes >= limit)) ||
            typeof handler.onRequestStart !== 'function' ||
            typeof handler.onResponseStart !== 'function' ||
            typeof handler.onResponseError !== 'function'
          ) {
            stopped = true;
            throw new Error('Unexpected provider request');
          }
          if (mutation) writes++;
          const guardedHandler = new Proxy(handler, {
            get(inner, key) {
              const callback = Reflect.get(inner, key, inner);
              if (key === 'onRequestStart') {
                return (controller, ...rest) => {
                  if (stopped || (mutation && starts >= limit)) {
                    stopped = true;
                    controller.abort(new Error('Deployment guard stopped'));
                    return;
                  }
                  if (mutation) starts++;
                  return callback.call(inner, controller, ...rest);
                };
              }
              if (key === 'onResponseStart') {
                return (controller, status, ...rest) => {
                  if ((status >= 300 && status < 400) || (mutation && status >= 400)) {
                    stopped = true;
                    controller.abort(new Error('Unexpected provider response'));
                    return;
                  }
                  return callback.call(inner, controller, status, ...rest);
                };
              }
              if (key === 'onResponseError') {
                return (...args) => {
                  if (mutation) stopped = true;
                  return callback.apply(inner, args);
                };
              }
              return typeof callback === 'function' ? callback.bind(inner) : callback;
            },
          });
          return original.dispatch({ ...options, allowH2: false }, guardedHandler);
        };
      }
      const value = Reflect.get(original, name, original);
      return typeof value === 'function' ? value.bind(original) : value;
    },
  });
  undici.setGlobalDispatcher(guarded);
}
