package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"regexp"
	"strings"
	"time"

	"github.com/joho/godotenv"
	pinecone "github.com/pinecone-io/go-pinecone/v2/pinecone"
	"go.mongodb.org/mongo-driver/v2/mongo"
	"go.mongodb.org/mongo-driver/v2/mongo/options"
)

var validRunID = regexp.MustCompile("^[a-z0-9][a-z0-9-]{5,48}$")

func main() {
	runID := flag.String("run-id", "", "unique actual benchmark run ID")
	flag.Parse()
	if !validRunID.MatchString(*runID) {
		fmt.Fprintln(os.Stderr, "provide a valid --run-id")
		os.Exit(2)
	}

	databaseName := "ArcherEval_" + *runID
	namespace := "archer-eval-" + *runID
	if databaseName == "Archer" || !strings.HasPrefix(namespace, "archer-eval-") {
		fmt.Fprintln(os.Stderr, "refusing cleanup outside the benchmark naming scheme")
		os.Exit(2)
	}
	if err := godotenv.Load("../.env"); err != nil {
		fmt.Fprintln(os.Stderr, "could not load local backend environment")
		os.Exit(1)
	}

	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()

	uri := os.Getenv("MONGO_URI")
	if uri == "" {
		fmt.Fprintln(os.Stderr, "MONGO_URI is unavailable")
		os.Exit(1)
	}
	mongoClient, err := mongo.Connect(
		options.Client().ApplyURI(uri).SetServerAPIOptions(
			options.ServerAPI(options.ServerAPIVersion1),
		),
	)
	if err != nil {
		fmt.Fprintln(os.Stderr, "MongoDB connection failed")
		os.Exit(1)
	}
	defer mongoClient.Disconnect(context.Background())
	if err := mongoClient.Ping(ctx, nil); err != nil {
		fmt.Fprintln(os.Stderr, "MongoDB ping failed")
		os.Exit(1)
	}

	apiKey := strings.TrimSpace(os.Getenv("PINECONE_API_KEY"))
	host := strings.TrimSpace(os.Getenv("PINECONE_INDEX_HOST"))
	if host == "" {
		host = strings.TrimSpace(os.Getenv("PINECONE_HOST"))
	}
	if apiKey == "" || host == "" {
		fmt.Fprintln(os.Stderr, "Pinecone configuration is unavailable")
		os.Exit(1)
	}
	pc, err := pinecone.NewClient(pinecone.NewClientParams{ApiKey: apiKey})
	if err != nil {
		fmt.Fprintln(os.Stderr, "Pinecone client initialization failed")
		os.Exit(1)
	}
	index, err := pc.Index(pinecone.NewIndexConnParams{
		Host: host, Namespace: namespace,
	})
	if err != nil {
		fmt.Fprintln(os.Stderr, "Pinecone namespace connection failed")
		os.Exit(1)
	}
	if err := index.DeleteAllVectorsInNamespace(ctx); err != nil {
		fmt.Fprintln(os.Stderr, "dedicated Pinecone namespace cleanup failed")
		os.Exit(1)
	}
	fmt.Printf("Deleted benchmark namespace %s\n", namespace)

	if err := mongoClient.Database(databaseName).Drop(ctx); err != nil {
		fmt.Fprintln(os.Stderr, "dedicated MongoDB database cleanup failed")
		os.Exit(1)
	}
	fmt.Printf("Dropped benchmark database %s\n", databaseName)
}
