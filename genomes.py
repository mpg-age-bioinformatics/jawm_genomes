import jawm
import os
from ftplib import FTP, error_perm
from typing import Optional, Tuple

AGEPY_IMAGE="mpgagebioinformatics/agepy:9acb5de"


def get_latest_ensembl_release(organism: Optional[str] = None) -> Tuple[str, bool]:
    """
    Connects to ftp://ftp.ensembl.org/pub/
    Finds the latest Ensembl release number.
    
    If `organism` is provided (e.g. 'homo_sapiens'), keeps lowering the release
    number until it finds a release where /pub/release-<N>/fasta/<organism>/ exists.

    Returns:
      (release_number_as_string, organism_available)
        - If organism is None -> returns (latest_release_number, True)
        - If organism is provided and not found in any release -> returns (latest_release_number, False)
          (you can change this behavior to raise if preferred)
    """
    ftp_server = "ftp.ensembl.org"
    base_dir = "/pub/"

    org = organism.lower() if organism else None

    ftp = FTP(ftp_server, timeout=30)
    ftp.login()
    try:
        ftp.cwd(base_dir)
        entries = ftp.nlst()

        releases = []
        for e in entries:
            if e.startswith("release-"):
                try:
                    num = int(e.split("-", 1)[1])
                    releases.append(num)
                except ValueError:
                    continue

        if not releases:
            raise RuntimeError("No Ensembl releases found on FTP server.")

        latest_num = max(releases)

        # No organism requested: just return latest
        if org is None:
            return str(latest_num), True

        # Walk backwards until organism is found or releases exhausted
        for rel in range(latest_num, 0, -1):
            # Check existence of /pub/release-<rel>/fasta/<organism>/
            org_dir = f"{base_dir}release-{rel}/fasta/{org}/"
            try:
                ftp.cwd(org_dir)
                return str(rel), True
            except error_perm:
                # Directory doesn't exist or no permission -> try previous release
                continue

        # Not found in any release (rare). Choose behavior:
        return str(latest_num), False

    finally:
        try:
            ftp.quit()
        except Exception:
            pass

def check_primary_assembly_exists(organism: str, release: int):
    """
    Checks whether a file ending with 'primary_assembly.fa.gz'
    exists for the given organism and release on the Ensembl FTP server.

    Example path:
      ftp://ftp.ensembl.org/pub/release-115/fasta/drosophila_melanogaster/dna/
      ftp://ftp.ensembl.org/pub/release-116/fasta/caenorhabditis_elegans/dna/

    Returns:
        primary_assembly  – if such a file exists
        toplelvel – otherwise
    """

    ftp_server = "ftp.ensembl.org"
    base_path = f"/pub/release-{release}/fasta/{organism}/dna/"

    ftp = FTP(ftp_server)
    ftp.login()  # anonymous login

    try:
        ftp.cwd(base_path)
    except Exception:
        ftp.quit()
        return False  # folder doesn't exist → organism or release may not be present

    # Get directory listing
    try:
        files = ftp.nlst()
    except Exception:
        ftp.quit()
        return False

    ftp.quit()

    if any(f.endswith("primary_assembly.fa.gz") for f in files) :
        return "primary_assembly"
    else:
        return "toplevel"

genomes_list=jawm.Process( 
    name="genomes_list",
    script="""#!/bin/bash
genomes {{extra_args}}
""",
    container=AGEPY_IMAGE,
    # here you can describe your variables
    desc={
        "extra_args": "",
    } 
)

download_gtf=jawm.Process( 
    name="download_gtf",
    when=lambda p: not os.path.isfile( os.path.join( p.var["output_folder"] , p.var["filename"].split( ".gz" )[0]   )  ) ,
    script="""#!/bin/bash
genomes gtf --organism {{organism}} --release {{release}} --dest {{output_folder}} --filename {{filename}} {{extra_args}}
cd {{output_folder}} 
unpigz {{filename}}
grep -v -i 'biotype "rRNA' {{organism}}.{{release}}.gtf | grep -v -i "Mt_rRNA" | grep -v -i srrna > {{organism}}.{{release}}.no.rRNA.gtf
""",
    container=AGEPY_IMAGE,
    var={
        "extra_args":"",
        "release":"last"
        },
    # here you can describe your variables
    desc={
        "organism": "An organism as listed in AGEpy, genones organisms (eg. homo_sapiens)",
        "release":"A release number as listed in AGEpy genomes release (eg. 115)  or 'last'", 
        "output_folder":"Folder for output.", # the prefix "mk." leads to the creation of this folder and volume mapping if you are using containers
        "filename":""
    } 
)

download_dna=jawm.Process( 
    name="download_dna",
    when=lambda p: not os.path.isfile( os.path.join( p.var["output_folder"] , p.var["filename"].split( ".gz" )[0]   )  ) ,
    script="""#!/bin/bash
genomes dna --organism {{organism}} --release {{release}} --seq-type {{seq_type}} --dest {{output_folder}} --filename {{filename}} {{extra_args}}
cd {{output_folder}} 
unpigz {{filename}}
fasta="{{filename}}" 
ln -s ./${fasta%.gz} {{organism}}.{{release}}.fa
""",
    container=AGEPY_IMAGE,
    var={
        "extra_args":"",
        "release":"last"
        },    # here you can describe your variables
    desc={
        "organism": "An organism as listed in AGEpy, genones organisms (eg. homo_sapiens)",
        "release":"A release number as listed in AGEpy genomes release (eg. 115)  or 'last'",
        "seq_type": "toplevel or primary_assembly",
        "output_folder":"Folder for output.", # the prefix "mk." leads to the creation of this folder and volume mapping if you are using containers
        "filename":""
    } 
)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    from jawm.utils import workflow, load_modules

    workflows, var, args, unknown_args = jawm.utils.parse_arguments( [ "main", "genomes", "releases", "organisms", "kallisto", "bwa", "test" ] )

    if workflow( [ "releases" ], workflows ) :
        genomes_list_=genomes_list.clone()
        genomes_list_["extra_args"] = "releases"
        genomes_list_.execute()
        jawm.Process.wait(genomes_list_.hash)
        print(genomes_list_.get_output())

    if workflow( [ "organisms" ], workflows ) :
        genomes_list_=genomes_list.clone()
        genomes_list_["extra_args"] = "organisms"
        genomes_list_.execute()
        jawm.Process.wait(genomes_list_.hash)
        print(genomes_list_.get_output())

    if workflow( [ "releases", "organisms" ], workflows ) :
        sys.exit()

    if workflow( [ "main", "genomes", "test", "kallisto", "bwa" ], workflows ) :
        if "seq_type" not in var :
            seq_type=check_primary_assembly_exists( var['organism'], var['release'] )
            jawm.Process.update( var={ "seq_type" : seq_type } )
            var["seq_type"]=seq_type

        # execute process
        download_gtf.var["filename"] = var["organism"] + "." + str(var["release"]) + ".gtf.gz"
        download_gtf.execute()

        download_dna.var["filename"] = var["organism"] + "." + str(var["release"]) + "." + var["seq_type"] + ".dna.fa.gz"
        download_dna.execute()

        jawm.Process.wait( [ download_gtf.hash, download_dna.hash ]  )
        print(download_gtf.get_output())
        print(download_dna.get_output())

    
    if workflow( [ "kallisto" ], workflows ) :

        # example command line usage:
        # release="115"
        # folder=/nexus/posix0/MAGE-flaski/service/genomes/jawm
        # for organism in mus_musculus homo_sapiens drosophila_melanogaster nothobranchius_furzeri danio_rerio ; do
        # echo "jawm genomes.py kallisto -l ${folder}/${organism}/${release}/jawm_logs -p yaml/hpc.yaml --global.var.mk.output_folder ${folder}/${organism}/${release}/ --global.var.organism ${organism}  --global.var.release ${release}"
        # done

        kallisto_dic={ 
            "mk.kallisto_index": os.path.join( 
                var["output_folder"], "kallisto_index" 
                ),
            "map.gtf_file": os.path.join( 
                var["output_folder"],
                f'{var["organism"]}.{var["release"]}.no.rRNA.gtf' 
                ),
            "map.fasta_file": os.path.join( 
                var["output_folder"], 
                f'{var["organism"]}.{var["release"]}.{var["seq_type"]}.dna.fa' 
                )
        }

        load_modules("jawm_kallisto")

        jawm.Process.update( var=kallisto_dic )

        kallisto.get_genome.execute()
        kallisto.writecdna.execute( kallisto.get_genome.hash )
        kallisto.indexer.execute( kallisto.writecdna.hash )

    ###########

    if workflow( [ "bwa" ], workflows ) :

        # example command line usage:
        # folder=/nexus/posix0/MAGE-flaski/service/genomes/jawm
        # jawm genomes.py bwa \
        #   -l ${folder}/caenorhabditis_elegans/115/jawm_logs \
        #   -p yaml/hpc.yaml \
        #   --global.var.mk.output_folder=${folder}/caenorhabditis_elegans/115/
        #   --global.var.organism caenorhabditis_elegans \ 
        #   --global.var.release 115 \ 

        bwa_dic={ 
            "mk.bwa_index": os.path.join( 
                var["output_folder"], f"{var['seq_type']}_bwa"
                ),
            "map.fasta_file": os.path.join( 
                var["output_folder"], 
                f'{var["organism"]}.{var["release"]}.{var["seq_type"]}.dna.fa' 
                ),
            "map.genomes_folder": Path(var["output_folder"]).parents[1]
        }

        load_modules("jawm_bwa")
        jawm.Process.update( var=bwa_dic )

        # generate indexes
        bwa.bwa_indexer.execute()


        

    if workflow( "test", workflows ) :

        # for the test workflow we also do something more (just for genomes)
        print("Test completed.")

    sys.exit(0)
