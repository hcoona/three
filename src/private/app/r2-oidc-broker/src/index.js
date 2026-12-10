export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === '/v1/credentials' && request.method === 'POST') {
      return Response.json(
        { code: 'dependency_unavailable' },
        { status: 503, headers: { 'cache-control': 'no-store' } },
      );
    }
    return new Response(null, { status: 404 });
  },
};
