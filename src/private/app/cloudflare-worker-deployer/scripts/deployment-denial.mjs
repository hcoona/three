const identityChallenge = 'Bearer realm="three", error="insufficient_scope"';

export async function deploymentDenial(response, url, token, fetchImpl = globalThis.fetch) {
  if (response.headers.get('www-authenticate') !== identityChallenge) {
    return 'Deployer returned HTTP 403 without the Deployer application challenge';
  }
  try {
    // The Deployer checks identity before decoding the request body. An empty
    // object cannot reach artifact admission or a provider mutation.
    const admission = await fetchImpl(url, {
      method: 'POST',
      redirect: 'error',
      signal: AbortSignal.timeout(10_000),
      headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
      body: '{}',
    });
    if (admission.status === 400 && (await admission.json())?.code === 'invalid_request') {
      return 'Deployer returned HTTP 403. The subsequent identity control was admitted. Verify the source revision and run artifact binding.';
    }
    if (admission.status === 403 && admission.headers.get('www-authenticate') === identityChallenge) {
      return 'Deployer returned HTTP 403. The subsequent identity control was denied. Verify signed workflow claims against the Deployer profile.';
    }
    if (admission.status === 401) {
      return 'Deployer returned HTTP 403 followed by HTTP 401 during identity diagnosis. The admission result is inconclusive.';
    }
  } catch {
    // Keep bearer values, raw response content and exception metadata out of logs.
  }
  return 'Deployer returned HTTP 403 from the Deployer with inconclusive admission diagnosis';
}
