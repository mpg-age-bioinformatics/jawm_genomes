import jawm
import os

genomes_list=jawm.Process( 
    name="genomes_list",
    script="""#!/bin/bash
genomes {{extra_args}}
""",
    container="mpgagebioinformatics/agepy:932dfe2",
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
    container="mpgagebioinformatics/agepy:932dfe2",
    var={"extra_args":""},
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
    container="mpgagebioinformatics/agepy:932dfe2",
    var={"extra_args":""},
    # here you can describe your variables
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
    from jawm.utils import workflow, load_modules

    workflows, var, args, unknown_args = jawm.utils.parse_arguments( [ "main", "genomes", "releases", "organisms", "test" ] )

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

    if workflow( [ "main", "genomes", "test" ], workflows ) :

        # execute process
        download_gtf.var["filename"] = download_gtf.var["organism"] + "." + str(download_gtf.var["release"]) + ".gtf.gz"
        download_gtf.execute()

        download_dna.var["filename"] = download_dna.var["organism"] + "." + str(download_dna.var["release"]) + "." + download_dna.var["seq_type"] + ".dna.fa.gz"
        download_dna.execute()

        jawm.Process.wait( [ download_gtf.hash, download_dna.hash ]  )
        print(download_gtf.get_output())
        print(download_dna.get_output())


    if workflow( "test", workflows ) :

        # for the test workflow we also do something more (just for genomes)
        print("Test completed.")

    sys.exit(0)
