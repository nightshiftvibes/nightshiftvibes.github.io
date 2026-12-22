# nightshiftvibes.github.io

The website of [nightshiftvibes](https://github.com/nightshiftvibes): small, honest apps for iPhone and Apple Watch.

Static HTML and CSS in English and German. No JavaScript, no cookies, no analytics, nothing loaded from third parties.

## Build

```bash
python3 build.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

It needs Python 3.9 or newer and no packages. The build checks all internal links and stops on external resources, placeholders (with `--publish`) and private data. GitHub Actions publishes `main` to GitHub Pages and rebuilds every night.

## License

The source code is licensed under the [Apache License 2.0](LICENSE). App names, icons and illustrations are not covered, see [ICONS-LICENSE.md](ICONS-LICENSE.md).
