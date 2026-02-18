# Contributing to OpenHelm

Thank you for your interest in contributing to OpenHelm! This project aims to create an open source marine computing platform that's accessible to sailors worldwide.

## Ways to Contribute

### Hardware
- PCB design review and improvements
- Testing with different marine equipment
- Enclosure designs (3D printable)
- Documentation of hardware builds
- BOM optimization and alternative parts

### Software
- OpenCPN web control plugin development (C++)
- Dashboard features and UI improvements (Svelte)
- Python library enhancements
- Testing and bug reports
- Platform compatibility (different Pi models)

### Documentation
- Wiki pages and tutorials
- Installation guides
- Video tutorials
- Translations
- Use case examples

### Testing
- Field testing on boats
- Integration testing with marine equipment
- Performance testing
- Security review

## Getting Started

### Development Environment

```bash
# Clone the repository
git clone https://github.com/openhelm/openhelm.git
cd openhelm

# For Python development
cd software/openhelm-core
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"

# For dashboard development
cd software/openhelm-dashboard
npm install
npm run dev

# For C++ plugin development
cd software/opencpn-web-control
mkdir build && cd build
cmake ..
make
```

### Hardware Development

We use KiCad 7+ for PCB design. Project files are in `hardware/*/kicad/`.

### Code Style

**Python**: Follow PEP 8, use Black for formatting
```bash
black .
ruff check .
```

**JavaScript/Svelte**: Use Prettier
```bash
npm run format
```

**C++**: Follow OpenCPN plugin conventions

### Commit Messages

Use conventional commits:
```
feat: add waypoint creation API endpoint
fix: correct NMEA checksum calculation
docs: update installation guide for Pi 5
chore: update dependencies
```

### Pull Request Process

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests if applicable
5. Update documentation
6. Submit a pull request

### Testing

```bash
# Python tests
pytest

# Dashboard tests
npm test

# Integration tests (requires hardware)
./scripts/integration-test.sh
```

## Project Structure

```
openhelm/
├── hardware/           # KiCad PCB designs
├── software/
│   ├── opencpn-web-control/   # C++ OpenCPN plugin
│   ├── openhelm-dashboard/    # Svelte web UI
│   └── openhelm-core/         # Python library
├── images/             # Pi image build scripts
├── docs/               # Documentation
└── tools/              # Utilities (Ansible, etc.)
```

## Communication

- **GitHub Issues**: Bug reports and feature requests
- **GitHub Discussions**: General questions and ideas
- **OpenMarine Forum**: Community discussion
- **IRC**: #openhelm on Libera.Chat

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help newcomers get started
- Keep discussions on-topic

## License

By contributing, you agree that your contributions will be licensed under:
- **Software**: MIT License
- **Hardware**: CERN-OHL-S-2.0
- **Documentation**: CC BY-SA 4.0

## Recognition

Contributors are recognized in:
- CONTRIBUTORS.md file
- Release notes
- Project documentation

Thank you for helping make marine computing more accessible!
