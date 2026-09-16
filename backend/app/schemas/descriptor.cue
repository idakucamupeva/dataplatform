// ===========================================================================
// Deklarativna šema data product deskriptora (CUE).
//
// Ova datoteka je drugi, deklarativni sloj validacije deskriptora, pored
// Pydantic ugovora u descriptor.py. Prednost CUE zapisa: šemu mogu da čitaju
// i menjaju i članovi federalnog upravljanja koji ne programiraju, a ista
// datoteka se može koristiti i van platforme (npr. `cue vet` u CI okruženju
// repozitorijuma data proizvoda).
//
// Provera:  cue vet -d '#DataProduct' descriptor.cue data-product-descriptor.yaml
// ===========================================================================
package dmp

#Name:           =~"^[a-z0-9]([a-z0-9-]{1,62}[a-z0-9])$"
#Semver:         =~"^[0-9]+\\.[0-9]+\\.[0-9]+$"
#Urn:            =~"^urn:[a-z0-9]+:"
#Kind:           "outputport" | "storage" | "workload" | "observability"
#Classification: "public" | "internal" | "confidential" | "restricted"
#Maturity:       "tactical" | "strategic"

#SchemaColumn: {
	name:            string & != ""
	dataType?:       string
	description?:    string
	nullable?:       bool
	pii:             bool | *false
	classification:  #Classification | *"internal"
	tags?: [...string]

	// Pravilo koje CUE izražava, a JSON Schema ne može: kolona koja nosi
	// lične podatke ne sme ostati javna ili interna.
	if pii {
		classification: "confidential" | "restricted"
	}
	...
}

#SLA: {
	intervalOfChange?: string
	timeliness?:       string
	upTime?:           string
	freshness?:        string
	...
}

#DataContract: {
	termsAndConditions?: string
	endpoint?:           string
	schema?: [...#SchemaColumn]
	SLA?:           #SLA
	billingPolicy?: string
	...
}

#Component: {
	id?:          #Urn
	name:         #Name
	displayName?: string
	description?: string
	kind:         #Kind
	version?:     #Semver
	technology?:  string
	platform?:    string
	useCaseTemplateId?:        string
	infrastructureTemplateId?: string
	dependsOn?: [...#Urn]
	tags?: [...string]
	outputPortType?: string
	specific?: {...}

	// Uslovno pravilo: izlazni port mora da objavi ugovor o podacima
	// (sa endpoint-om i šemom; prazan ugovor se ne računa).
	if kind == "outputport" {
		dataContract: #DataContract & {
			endpoint: string & != ""
			schema: [...#SchemaColumn]
		}
	}
	if kind != "outputport" {
		dataContract?: #DataContract
	}
	...
}

#DataProduct: {
	apiVersion: "dataproduct.dmp.io/v1"
	kind:       "DataProduct"
	metadata: {
		id?:          #Urn
		name:         #Name
		displayName?: string
		domain:       #Name
		version:      #Semver
		description?: string
		owner?:       string
		email?:       string
		maturity:     #Maturity | *"tactical"
		tags?: [...string]
		informationSLA?: string
		...
	}
	spec: {
		components: [...#Component]
		dependsOn: [...#Urn]
		...
	}
	...
}
