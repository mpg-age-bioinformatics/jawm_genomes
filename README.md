# jawm_genomes

This is a jawm genomes module.

Installing jawm:
```
pip install git+ssh://git@github.com/mpg-age-bioinformatics/jawm.git
```
For more information on jawm please visit jawm's repo on [GitHub.com](https://github.com/mpg-age-bioinformatics/jawm/tree/main).

Example usage:
```
# clone this module
git clone git@github.com:mpg-age-bioinformatics/jawm_genomes.git

cd jawm_genomes

# download test data
jawm-test -r download

# docker
jawm genomes.py genomes -p ./yaml/docker.yaml

# slurm & apptainer with multiple yaml files
jawm genomes.py genomes -p ./yaml/vars.yaml ./yaml/hpc.yaml
```

Additional jawm workflows are available [here (GitHub.com)](https://github.com/mpg-age-bioinformatics?q=jawm_&type=all&language=&sort=).
