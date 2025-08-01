#!/bin/bash

# PaperNarrate - Research Paper to Video Converter
# Installation Script with Piper TTS

set -e  # Exit on any error

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_NAME="PaperNarrate"

echo "PaperNarrate - Research Paper to Video Converter Installation"
echo "============================================================="

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to install system packages on Ubuntu/Debian
install_ubuntu_deps() {
    echo "Installing system dependencies for Ubuntu/Debian..."
    sudo apt update
    sudo apt install -y \
        poppler-utils \
        libcairo2-dev \
        libpoppler-dev \
        ffmpeg \
        parallel \
        python3-dev \
        python3-pip \
        python3-venv \
        pkg-config \
        libcairo2-dev \
        libgirepository1.0-dev \
        wget \
        curl
    
    echo "✓ System dependencies installed"
}

# Function to install system packages on macOS
install_macos_deps() {
    echo "Installing system dependencies for macOS..."
    
    # Check if Homebrew is installed
    if ! command_exists brew; then
        echo "Installing Homebrew..."
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    fi
    
    brew install \
        poppler \
        cairo \
        ffmpeg \
        parallel \
        python3 \
        pkg-config \
        wget
    
    echo "✓ macOS dependencies installed"
}

# Function to create Python virtual environment and install packages
setup_python_env() {
    echo "Setting up Python environment..."
    
    # Create virtual environment
    python3 -m venv venv
    source venv/bin/activate
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install Python dependencies (updated for Piper TTS)
    pip install \
        piper-tts>=1.2.0 \
        pycairo>=1.20.0 \
        PyPDF2>=3.0.0 \
        Pillow>=9.0.0 \
        opencv-python>=4.5.0 \
        argparse \
        pathlib \
        requests
    
    echo "✓ Python environment setup complete"
    echo "To activate the environment, run: source venv/bin/activate"
}

# Function to download Piper TTS models
setup_piper_models() {
    echo "Setting up Piper TTS voice models..."
    
    # Create models directory
    mkdir -p models
    cd models
    
    # Download English voice models (multiple options)
    echo "Downloading English voice models..."
    
    # Lessac - Medium quality (default)
    if [ ! -f "en_US-lessac-medium.onnx" ]; then
        echo "Downloading en_US-lessac-medium model..."
        wget "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx?download=true" \
          -O en_US-lessac-medium.onnx
        wget "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json?download=true" \
          -O en_US-lessac-medium.onnx.json
    fi
    
    # Amy - Medium quality (alternative female voice)
    if [ ! -f "en_US-amy-medium.onnx" ]; then
        echo "Downloading en_US-amy-medium model..."
        wget "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/amy/medium/en_US-amy-medium.onnx?download=true" \
          -O en_US-amy-medium.onnx
        wget "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/amy/medium/en_US-amy-medium.onnx.json?download=true" \
          -O en_US-amy-medium.onnx.json
    fi
    
    # Ryan - High quality (male voice)
    if [ ! -f "en_US-ryan-high.onnx" ]; then
        echo "Downloading en_US-ryan-high model..."
        wget "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/ryan/high/en_US-ryan-high.onnx?download=true" \
          -O en_US-ryan-high.onnx
        wget "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/ryan/high/en_US-ryan-high.onnx.json?download=true" \
          -O en_US-ryan-high.onnx.json
    fi
    
    cd ..
    echo "✓ Piper TTS models downloaded"
}

# Function to create configuration files
create_config_files() {
    echo "Creating configuration files..."
    
    mkdir -p config templates examples
    
    # Create PaperNarrate configuration
    cat > config/papernarrate_config.json << 'EOF'
{
  "video": {
    "output_resolution": "1920x1080",
    "frame_rate": 30,
    "codec": "libx264",
    "crf": 23,
    "preset": "medium",
    "gop_size": 60
  },
  "audio": {
    "sample_rate": 22050,
    "codec": "aac",
    "bitrate": "128k"
  },
  "animation": {
    "figure_duration": 3.0,
    "transition_duration": 0.5,
    "zoom_factor": 1.2,
    "pan_speed": 0.1
  },
  "piper": {
    "voice_model": "en_US-lessac-medium",
    "model_path": "./models/",
    "quality": "medium",
    "speaker_id": 0,
    "noise_scale": 0.667,
    "length_scale": 1.0
  },
  "processing": {
    "parallel_jobs": 4,
    "temp_dir": "/tmp/papernarrate",
    "cleanup": true
  }
}
EOF

    # Create voice profiles with Piper TTS voices
    cat > config/piper_voices.json << 'EOF'
{
  "english": {
    "female": {
      "high_quality": ["en_US-lessac-high"],
      "medium_quality": ["en_US-lessac-medium", "en_US-amy-medium"],
      "low_quality": ["en_US-danny-low"]
    },
    "male": {
      "high_quality": ["en_US-ryan-high"],
      "medium_quality": ["en_US-ryan-medium"],
      "low_quality": ["en_US-ryan-low"]
    },
    "british": {
      "medium_quality": ["en_GB-alan-medium", "en_GB-southern_english_female-low"]
    }
  },
  "spanish": {
    "female": ["es_ES-mls_10246-low"],
    "male": ["es_MX-claude-high"]
  },
  "french": {
    "female": ["fr_FR-mls_1840-low"],
    "male": ["fr_FR-upmc-medium"]
  },
  "german": {
    "female": ["de_DE-thorsten-high"],
    "male": ["de_DE-mls_14706-low"]
  },
  "italian": {
    "female": ["it_IT-riccardo-x_low"],
    "male": ["it_IT-mls_12554-low"]
  }
}
EOF

    # Create FFmpeg metadata template
    cat > templates/ffmetadata_template.txt << 'EOF'
;FFMETADATA1
title=Research Paper Video Presentation
artist=PaperNarrate (Piper TTS)
comment=Generated from academic PDF paper using open-source TTS

[CHAPTER]
TIMEBASE=1/1000
START=0
END=5000
title=Title

[CHAPTER]
TIMEBASE=1/1000
START=5000
END=15000
title=Abstract

[CHAPTER]
TIMEBASE=1/1000
START=15000
END=30000
title=Figures

[CHAPTER]
TIMEBASE=1/1000
START=30000
END=40000
title=Conclusions
EOF

    # Create example usage script
    cat > examples/example_usage.sh << 'EOF'
#!/bin/bash

# Example usage scripts for PaperNarrate with Piper TTS

echo "PaperNarrate - Research Paper to Video Converter - Usage Examples"
echo "================================================================="

# Basic usage
echo "1. Basic conversion:"
echo "./papernarrate research_paper.pdf -o output.mp4"
echo ""

# Custom voice
echo "2. Different voice:"
echo "./papernarrate paper.pdf -o output.mp4 --voice en_US-amy-medium"
echo ""

# Custom resolution
echo "3. Different resolution:"
echo "./papernarrate paper.pdf -o output.mp4 --resolution 1280x720"
echo ""

# Batch processing
echo "4. Batch processing research papers:"
echo "find . -name '*.pdf' | parallel ./papernarrate {} -o output/{/.}_video.mp4"
echo ""

# High quality male voice
echo "5. High quality male voice:"
echo "./papernarrate paper.pdf -o output.mp4 --voice en_US-ryan-high"
echo ""

# Custom config
echo "6. Using custom configuration:"
echo "./papernarrate paper.pdf -o output.mp4 -c config/papernarrate_config.json"
echo ""

# Academic conference batch processing
echo "7. Conference proceedings batch:"
echo "for paper in conference_papers/*.pdf; do"
echo "    ./papernarrate \"\$paper\" --voice en_US-ryan-high -o \"videos/\$(basename \"\$paper\" .pdf).mp4\""
echo "done"
EOF

    chmod +x examples/example_usage.sh

    echo "✓ Configuration files created"
}

# Function to create wrapper script
create_wrapper_script() {
    echo "Creating wrapper script..."
    
    cat > papernarrate << 'EOF'
#!/bin/bash

# PaperNarrate - Research Paper to Video Converter Wrapper Script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Activate virtual environment if it exists
if [ -f "$SCRIPT_DIR/venv/bin/activate" ]; then
    source "$SCRIPT_DIR/venv/bin/activate"
fi

# Set default config if not specified
if [ -z "$PAPERNARRATE_CONFIG" ]; then
    export PAPERNARRATE_CONFIG="$SCRIPT_DIR/config/papernarrate_config.json"
fi

# Run the main Python script
python3 "$SCRIPT_DIR/papernarrate.py" "$@"
EOF

    chmod +x papernarrate
    echo "✓ Wrapper script 'papernarrate' created"
}

# Function to test Piper TTS installation
test_piper_installation() {
    echo "Testing Piper TTS installation..."
    
    # Test if piper command is available
    if command_exists piper; then
        echo "✓ Piper TTS command found"
        
        # Test with simple text if models are available
        if [ -f "models/en_US-lessac-medium.onnx" ]; then
            echo "Testing voice synthesis..."
            echo "This is a test of PaperNarrate with Piper TTS." | piper --model models/en_US-lessac-medium.onnx --output_file test_output.wav 2>/dev/null || {
                echo "⚠ Voice synthesis test failed, but installation seems correct"
            }
            
            if [ -f "test_output.wav" ]; then
                echo "✓ Voice synthesis test successful"
                rm -f test_output.wav
            fi
        fi
    else
        echo "⚠ Piper TTS command not found in PATH"
        echo "  You may need to add the piper executable to your PATH"
    fi
}

# Function to run comprehensive tests
run_tests() {
    echo "Running system tests..."
    
    # Test poppler installation
    if command_exists pdftohtml && command_exists pdftocairo; then
        echo "✓ Poppler tools installed correctly"
    else
        echo "✗ Poppler tools not found"
        return 1
    fi
    
    # Test FFmpeg installation
    if command_exists ffmpeg; then
        echo "✓ FFmpeg installed correctly"
    else
        echo "✗ FFmpeg not found"
        return 1
    fi
    
    # Test GNU Parallel
    if command_exists parallel; then
        echo "✓ GNU Parallel installed correctly"
    else
        echo "✗ GNU Parallel not found"
        return 1
    fi
    
    # Test Python packages (if virtual environment is active)
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
        python3 -c "import cairo, PIL; print('✓ Core Python packages installed correctly')" 2>/dev/null || {
            echo "✗ Some Python packages are missing"
            return 1
        }
        
        # Test Piper TTS package
        python3 -c "import subprocess; subprocess.run(['piper', '--help'], capture_output=True)" 2>/dev/null && {
            echo "✓ Piper TTS Python integration working"
        } || {
            echo "⚠ Piper TTS integration may have issues"
        }
    fi
    
    # Test Piper TTS specifically
    test_piper_installation
    
    echo "✓ System tests completed!"
}

# Function to show usage information
show_usage_info() {
    echo ""
    echo "PaperNarrate installation complete! 🎉"
    echo ""
    echo "Next steps:"
    echo "1. Test the installation: ./papernarrate --help"
    echo "2. Process a research paper: ./papernarrate paper.pdf -o output.mp4"
    echo "3. Try different voices: ./papernarrate paper.pdf --voice en_US-amy-medium -o output.mp4"
    echo ""
    echo "Available voices:"
    echo "- en_US-lessac-medium (female, default)"
    echo "- en_US-amy-medium (female, alternative)"
    echo "- en_US-ryan-high (male, high quality)"
    echo ""
    echo "For WSL/Windows users:"
    echo "- Run this script inside WSL2 Ubuntu environment"
    echo "- Access files via \\\\wsl\$\\Ubuntu\\home\\<user>\\PaperNarrate"
    echo ""
    echo "Benefits of PaperNarrate with Piper TTS:"
    echo "✓ Completely offline - no internet required after setup"
    echo "✓ No API costs or usage limits"
    echo "✓ High-quality neural voices"
    echo "✓ Privacy-focused - no data sent to cloud services"
    echo "✓ Fast generation - faster than real-time"
    echo "✓ Perfect for academic research papers"
    echo ""
    echo "Example commands:"
    echo "  ./examples/example_usage.sh  # Show usage examples"
    echo "  ls models/                   # List available voice models"
    echo "  cat config/papernarrate_config.json # View configuration"
}

# Main installation flow
main() {
    cd "$SCRIPT_DIR"
    
    echo "Detecting operating system..."
    
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        if command_exists apt; then
            install_ubuntu_deps
        else
            echo "This script supports Ubuntu/Debian. Please install dependencies manually."
            echo "Required packages: poppler-utils, libcairo2-dev, ffmpeg, parallel, wget"
            exit 1
        fi
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        install_macos_deps
    else
        echo "Unsupported operating system: $OSTYPE"
        echo "Please install dependencies manually."
        exit 1
    fi
    
    setup_python_env
    setup_piper_models
    create_config_files
    create_wrapper_script
    
    # Run tests unless skipped
    if [ "$SKIP_TESTS" != "true" ]; then
        echo ""
        if run_tests; then
            echo "✓ Installation verified successfully!"
        else
            echo "⚠ Installation completed with warnings. Please check the output above."
        fi
    fi
    
    show_usage_info
}

# Parse command line arguments
SKIP_TESTS=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-tests)
            SKIP_TESTS=true
            shift
            ;;
        --help|-h)
            echo "Usage: $0 [--skip-tests] [--help]"
            echo ""
            echo "PaperNarrate - Research Paper to Video Converter Installation"
            echo ""
            echo "Options:"
            echo "  --skip-tests    Skip the post-installation tests"
            echo "  --help, -h      Show this help message"
            echo ""
            echo "This script installs:"
            echo "- System dependencies (Poppler, Cairo, FFmpeg, etc.)"
            echo "- Python virtual environment with required packages"
            echo "- Piper TTS with multiple voice models"
            echo "- Configuration files and examples"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# Run main installation
main