"""Inspect official linux/amd64 images without downloading their layers.

Gzip ISIZE is modulo 4 GiB, so this is a lower-bound planning measurement,
not a guarantee of disk use. Docker stats and df must be checked after pulls.
"""
import concurrent.futures
import json
import struct
import urllib.request

IMAGES = [('directus/directus', '12.6.0'), ('n8nio/n8n', '2.47.7'),
          ('library/mysql', '8.4'), ('library/python', '3.12-slim'),
          ('library/nginx', 'stable-alpine')]


def fetch(url, headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30)


def read_json(url, headers=None):
    with fetch(url, headers) as response:
        return json.load(response)


def inspect(repo, tag):
    token = read_json('https://auth.docker.io/token?service=registry.docker.io&scope=repository:' + repo + ':pull')['token']
    headers = {'Authorization': 'Bearer ' + token, 'Accept': ', '.join([
        'application/vnd.oci.image.index.v1+json',
        'application/vnd.docker.distribution.manifest.list.v2+json',
        'application/vnd.oci.image.manifest.v1+json',
        'application/vnd.docker.distribution.manifest.v2+json'])}
    base = 'https://registry-1.docker.io/v2/' + repo + '/'
    with fetch(base + 'manifests/' + tag, headers) as response:
        digest = response.headers['Docker-Content-Digest']
        manifest = json.load(response)
    if 'manifests' in manifest:
        selected = next(x for x in manifest['manifests'] if x.get('platform', {}).get('architecture') == 'amd64'
                        and x['platform'].get('os') == 'linux')
        digest = selected['digest']
        manifest = read_json(base + 'manifests/' + digest, headers)

    def layer_size(layer):
        if layer['mediaType'].endswith('.tar'):
            return layer['size']
        if not layer['mediaType'].endswith('gzip'):
            return None
        size = layer['size']
        with fetch(base + 'blobs/' + layer['digest'], {**headers, 'Range': f'bytes={size - 4}-{size - 1}'}) as response:
            if response.status != 206:
                raise ValueError('Registry did not honor byte range; download cancelled')
            return struct.unpack('<I', response.read(4))[0]

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        sizes = list(pool.map(layer_size, manifest['layers']))
        unpacked = sum(x for x in sizes if x is not None)
    return {'image': repo + ':' + tag, 'pinned': repo + '@' + digest,
            'compressed_bytes': sum(x['size'] for x in manifest['layers']),
            'unpacked_lower_bound_bytes': unpacked,
            'unmeasured_layers': sizes.count(None)}


if __name__ == '__main__':
    results = [inspect(*image) for image in IMAGES]
    print(json.dumps({'platform': 'linux/amd64', 'images': results,
                     'unpacked_lower_bound_GiB': round(sum(x['unpacked_lower_bound_bytes'] for x in results) / 2**30, 3),
                     'note': 'Excludes writable data, Docker, builds and backup space; gzip sizes wrap at 4 GiB.'}, indent=2))
