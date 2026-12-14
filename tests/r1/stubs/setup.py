from setuptools import setup
setup(
    name="cotuamp-r1-test-stubs",
    version="1.0",
    py_modules=["cotu_r1_stubimpl"],
    entry_points={
        "console_scripts": [
            "vsearch = cotu_r1_stubimpl:vsearch_main",
            "flash2 = cotu_r1_stubimpl:flash2_main",
            "fastqc = cotu_r1_stubimpl:fastqc_main",
        ]
    },
)
